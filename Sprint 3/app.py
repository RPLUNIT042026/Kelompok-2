import json
import math
import os
import re
import secrets
import sqlite3
import uuid

from flask import Flask, current_app, g, jsonify, render_template, request, session


PAYMENT_METHODS = ("QRIS", "Transfer Bank", "DANA", "OVO", "GoPay")
SHIPPING_OPTIONS = {
    "Reguler": 18000,
    "Ekspres": 30000,
    "Hari Ini": 45000,
}

PRODUCT_SELECT = """
    SELECT p.id, p.slug, p.name, p.brand, p.category, p.description,
           p.sensor, p.resolution_mp, p.video, p.feature, p.price, p.stock,
           d.iso_min, d.iso_max, d.aperture_min, d.aperture_max,
           d.shutter_speeds
    FROM products AS p
    JOIN digital_twins AS d ON d.product_id = p.id
"""


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32),
        DATABASE=os.path.join(app.instance_path, "canonian.sqlite"),
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    db = sqlite3.connect(app.config["DATABASE"], timeout=10)
    try:
        with open(os.path.join(os.path.dirname(__file__), "database", "schema.sql"), encoding="utf-8") as file:
            db.executescript(file.read())
        with open(os.path.join(os.path.dirname(__file__), "database", "seed.sql"), encoding="utf-8") as file:
            db.executescript(file.read())
        db.commit()
    finally:
        db.close()

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/products")
    def list_products():
        search = request.args.get("search", "").strip()
        category = request.args.get("category", "").strip()
        filters = []
        values = []
        if search:
            pattern = f"%{search}%"
            filters.append("(p.name LIKE ? OR p.brand LIKE ? OR p.category LIKE ? OR p.description LIKE ?)")
            values.extend((pattern, pattern, pattern, pattern))
        if category and category != "Semua":
            filters.append("p.category = ?")
            values.append(category)
        sql = PRODUCT_SELECT
        if filters:
            sql += " WHERE " + " AND ".join(filters)
        sql += " ORDER BY p.id"
        products = [serialize_product(row) for row in get_db().execute(sql, values)]
        return jsonify(products)

    @app.get("/api/products/<int:product_id>")
    def product_detail(product_id):
        product = get_product(product_id)
        if not product:
            return api_error("Produk tidak ditemukan.", 404)
        return jsonify(serialize_product(product))

    @app.post("/api/products/<int:product_id>/simulate")
    def simulate(product_id):
        product = get_product(product_id)
        if not product:
            return api_error("Produk tidak ditemukan.", 404)

        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")
        try:
            iso = int(payload["iso"])
            aperture = float(payload["aperture"])
            shutter = str(payload["shutter"])
        except (KeyError, TypeError, ValueError):
            return api_error("ISO, aperture, dan shutter wajib diisi dengan nilai yang valid.")

        shutters = json.loads(product["shutter_speeds"])
        if not product["iso_min"] <= iso <= product["iso_max"]:
            return api_error(f"ISO harus berada di antara {product['iso_min']} dan {product['iso_max']}.")
        if not math.isfinite(aperture) or not product["aperture_min"] <= aperture <= product["aperture_max"]:
            return api_error(
                f"Aperture harus berada di antara f/{product['aperture_min']} dan f/{product['aperture_max']}."
            )
        if shutter not in shutters:
            return api_error("Kecepatan rana tidak tersedia untuk kamera ini.")

        shutter_seconds = shutter_to_seconds(shutter)
        stops = (
            math.log2(iso / 100)
            + 2 * math.log2(5.6 / aperture)
            + math.log2(shutter_seconds / (1 / 125))
        )
        if stops < -1:
            exposure = "Cenderung gelap"
        elif stops > 1:
            exposure = "Cenderung terang"
        else:
            exposure = "Seimbang"
        return jsonify({"stops": round(stops, 2), "exposure": exposure})

    @app.get("/api/cart")
    def get_cart():
        return jsonify(cart_snapshot())

    @app.post("/api/cart/items")
    def add_cart_item():
        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")
        try:
            product_id = int(payload["product_id"])
            quantity = int(payload.get("quantity", 1))
        except (KeyError, TypeError, ValueError):
            return api_error("Produk dan jumlah harus berupa angka.")
        if quantity < 1:
            return api_error("Jumlah minimal satu.")
        product = get_product(product_id)
        if not product:
            return api_error("Produk tidak ditemukan.", 404)

        cart_id = get_cart_id()
        db = get_db()
        existing = db.execute(
            "SELECT quantity FROM cart_items WHERE cart_id = ? AND product_id = ?",
            (cart_id, product_id),
        ).fetchone()
        new_quantity = quantity + (existing["quantity"] if existing else 0)
        if new_quantity > product["stock"]:
            return api_error("Jumlah melebihi stok yang tersedia.", 409)
        db.execute(
            """
            INSERT INTO cart_items (cart_id, product_id, quantity) VALUES (?, ?, ?)
            ON CONFLICT(cart_id, product_id) DO UPDATE SET quantity = excluded.quantity
            """,
            (cart_id, product_id, new_quantity),
        )
        db.commit()
        return jsonify(cart_snapshot()), 201

    @app.put("/api/cart/items/<int:product_id>")
    def update_cart_item(product_id):
        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")
        try:
            quantity = int(payload["quantity"])
        except (KeyError, TypeError, ValueError):
            return api_error("Jumlah harus berupa angka.")
        if quantity < 1:
            return api_error("Jumlah minimal satu.")
        product = get_product(product_id)
        if not product:
            return api_error("Produk tidak ditemukan.", 404)
        cart_id = get_cart_id()
        item = get_db().execute(
            "SELECT id FROM cart_items WHERE cart_id = ? AND product_id = ?",
            (cart_id, product_id),
        ).fetchone()
        if not item:
            return api_error("Item tidak ditemukan di keranjang.", 404)
        if quantity > product["stock"]:
            return api_error("Jumlah melebihi stok yang tersedia.", 409)
        db = get_db()
        db.execute(
            "UPDATE cart_items SET quantity = ? WHERE cart_id = ? AND product_id = ?",
            (quantity, cart_id, product_id),
        )
        db.commit()
        return jsonify(cart_snapshot())

    @app.delete("/api/cart/items/<int:product_id>")
    def remove_cart_item(product_id):
        db = get_db()
        db.execute(
            "DELETE FROM cart_items WHERE cart_id = ? AND product_id = ?",
            (get_cart_id(), product_id),
        )
        db.commit()
        return jsonify(cart_snapshot())

    @app.post("/api/checkout")
    def checkout():
        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")
        name = str(payload.get("name", "")).strip()
        phone = str(payload.get("phone", "")).strip()
        address = str(payload.get("address", "")).strip()
        city = str(payload.get("city", "")).strip()
        shipping = str(payload.get("shipping", "")).strip()
        if not 2 <= len(name) <= 100:
            return api_error("Nama penerima harus berisi 2–100 karakter.")
        if not 8 <= len(re.sub(r"\D", "", phone)) <= 16:
            return api_error("Nomor telepon harus berisi 8–16 digit.")
        if not 8 <= len(address) <= 250 or not 2 <= len(city) <= 100:
            return api_error("Alamat atau kota belum lengkap.")
        if shipping not in SHIPPING_OPTIONS:
            return api_error("Pilih opsi pengiriman yang tersedia.")

        cart_id = get_cart_id()
        db = get_db()
        with db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(
                """
                SELECT p.id, p.name, p.price, p.stock, c.quantity
                FROM cart_items AS c JOIN products AS p ON p.id = c.product_id
                WHERE c.cart_id = ? ORDER BY p.id
                """,
                (cart_id,),
            ).fetchall()
            if not rows:
                return api_error("Keranjang masih kosong.")
            if any(row["quantity"] > row["stock"] for row in rows):
                return api_error("Stok produk berubah. Periksa kembali keranjang.", 409)

            subtotal = sum(row["price"] * row["quantity"] for row in rows)
            shipping_cost = SHIPPING_OPTIONS[shipping]
            order_id = f"CC-{uuid.uuid4().hex[:10].upper()}"
            db.execute(
                """
                INSERT INTO orders
                    (id, cart_id, recipient, phone, address, city, shipping,
                     shipping_cost, subtotal, total, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'menunggu_pembayaran')
                """,
                (order_id, cart_id, name, phone, address, city, shipping,
                 shipping_cost, subtotal, subtotal + shipping_cost),
            )
            for row in rows:
                db.execute(
                    """
                    INSERT INTO order_items
                        (order_id, product_id, product_name, quantity, unit_price, subtotal)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (order_id, row["id"], row["name"], row["quantity"],
                     row["price"], row["price"] * row["quantity"]),
                )
            db.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart_id,))
            add_notification(
                db,
                cart_id,
                order_id,
                "Pesanan dibuat",
                f"Pesanan {order_id} siap dibayar dengan total {format_rupiah(subtotal + shipping_cost)}.",
            )
        session["active_order_id"] = order_id
        return jsonify(order_snapshot(order_id, cart_id)), 201

    @app.get("/api/orders/<order_id>")
    def get_order(order_id):
        order = order_snapshot(order_id, get_cart_id())
        if not order:
            return api_error("Pesanan tidak ditemukan.", 404)
        return jsonify(order)

    @app.post("/api/orders/<order_id>/pay")
    def pay_order(order_id):
        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")
        method = str(payload.get("method", ""))
        outcome = str(payload.get("outcome", ""))
        if method not in PAYMENT_METHODS:
            return api_error("Metode pembayaran tidak tersedia.")
        if outcome not in ("success", "failure"):
            return api_error("Pilih hasil pembayaran simulasi.")

        cart_id = get_cart_id()
        db = get_db()
        with db:
            db.execute("BEGIN IMMEDIATE")
            order = db.execute(
                "SELECT * FROM orders WHERE id = ? AND cart_id = ?",
                (order_id, cart_id),
            ).fetchone()
            if not order:
                return api_error("Pesanan tidak ditemukan.", 404)
            if order["status"] == "diproses":
                return api_error("Pesanan ini sudah dibayar.", 409)
            if order["status"] not in ("menunggu_pembayaran", "pembayaran_gagal"):
                return api_error("Status pesanan tidak dapat dibayar.")

            if outcome == "success":
                items = db.execute(
                    "SELECT product_id, quantity FROM order_items WHERE order_id = ?",
                    (order_id,),
                ).fetchall()
                for item in items:
                    product = db.execute(
                        "SELECT stock FROM products WHERE id = ?", (item["product_id"],)
                    ).fetchone()
                    if not product or product["stock"] < item["quantity"]:
                        return api_error("Stok tidak lagi mencukupi. Pesanan belum dibayar.", 409)
                for item in items:
                    db.execute(
                        "UPDATE products SET stock = stock - ? WHERE id = ?",
                        (item["quantity"], item["product_id"]),
                    )
                payment_status = "sukses"
                order_status = "diproses"
                message = f"Pembayaran {order_id} berhasil. Pesanan sedang diproses."
            else:
                payment_status = "gagal"
                order_status = "pembayaran_gagal"
                message = f"Pembayaran {order_id} gagal. Anda dapat mencoba kembali."

            db.execute(
                """
                INSERT INTO payments (order_id, method, amount, status, paid_at, attempt_count)
                VALUES (?, ?, ?, ?, CASE WHEN ? = 'sukses' THEN CURRENT_TIMESTAMP END, 1)
                ON CONFLICT(order_id) DO UPDATE SET
                    method = excluded.method,
                    amount = excluded.amount,
                    status = excluded.status,
                    paid_at = excluded.paid_at,
                    attempt_count = payments.attempt_count + 1
                """,
                (order_id, method, order["total"], payment_status, payment_status),
            )
            db.execute("UPDATE orders SET status = ? WHERE id = ?", (order_status, order_id))
            add_notification(db, cart_id, order_id, "Status pembayaran diperbarui", message)
        return jsonify(order_snapshot(order_id, cart_id))

    @app.get("/api/notifications")
    def notifications():
        rows = get_db().execute(
            """
            SELECT id, order_id, title, message, is_read, created_at
            FROM notifications WHERE cart_id = ?
            ORDER BY id DESC LIMIT 20
            """,
            (get_cart_id(),),
        ).fetchall()
        return jsonify({
            "items": [dict(row) for row in rows],
            "unread": sum(not row["is_read"] for row in rows),
        })

    @app.post("/api/notifications/read")
    def mark_notifications_read():
        db = get_db()
        db.execute("UPDATE notifications SET is_read = 1 WHERE cart_id = ?", (get_cart_id(),))
        db.commit()
        return jsonify({"ok": True})

    @app.teardown_appcontext
    def close_db(_error=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    return app


def get_db():
    if "db" not in g:
        db = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        g.db = db
    return g.db


def json_payload():
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def get_cart_id():
    if "cart_id" not in session:
        session["cart_id"] = secrets.token_urlsafe(24)
    return session["cart_id"]


def get_product(product_id):
    return get_db().execute(PRODUCT_SELECT + " WHERE p.id = ?", (product_id,)).fetchone()


def serialize_product(row):
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "brand": row["brand"],
        "category": row["category"],
        "description": row["description"],
        "sensor": row["sensor"],
        "resolution_mp": row["resolution_mp"],
        "video": row["video"],
        "feature": row["feature"],
        "price": row["price"],
        "stock": row["stock"],
        "twin": {
            "iso_min": row["iso_min"],
            "iso_max": row["iso_max"],
            "aperture_min": row["aperture_min"],
            "aperture_max": row["aperture_max"],
            "shutter_speeds": json.loads(row["shutter_speeds"]),
        },
    }


def cart_snapshot():
    rows = get_db().execute(
        """
        SELECT p.id, p.name, p.brand, p.category, p.price, p.stock, c.quantity,
               p.price * c.quantity AS subtotal
        FROM cart_items AS c JOIN products AS p ON p.id = c.product_id
        WHERE c.cart_id = ? ORDER BY p.id
        """,
        (get_cart_id(),),
    ).fetchall()
    items = [dict(row) for row in rows]
    return {
        "items": items,
        "count": sum(item["quantity"] for item in items),
        "subtotal": sum(item["subtotal"] for item in items),
    }


def order_snapshot(order_id, cart_id):
    db = get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id = ? AND cart_id = ?", (order_id, cart_id)
    ).fetchone()
    if not order:
        return None
    items = db.execute(
        """
        SELECT product_name, quantity, unit_price, subtotal
        FROM order_items WHERE order_id = ? ORDER BY id
        """,
        (order_id,),
    ).fetchall()
    payment = db.execute(
        "SELECT method, amount, status, paid_at, attempt_count FROM payments WHERE order_id = ?",
        (order_id,),
    ).fetchone()
    result = dict(order)
    result["items"] = [dict(row) for row in items]
    result["payment"] = dict(payment) if payment else None
    return result


def add_notification(db, cart_id, order_id, title, message):
    db.execute(
        """
        INSERT INTO notifications (cart_id, order_id, title, message)
        VALUES (?, ?, ?, ?)
        """,
        (cart_id, order_id, title, message),
    )


def shutter_to_seconds(value):
    fraction = re.fullmatch(r"1/(\d+)s", value)
    if fraction:
        return 1 / int(fraction.group(1))
    return float(value.removesuffix("s"))


def format_rupiah(amount):
    return f"Rp{amount:,.0f}".replace(",", ".")


def api_error(message, status=400):
    return jsonify({"error": message}), status


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=False)
