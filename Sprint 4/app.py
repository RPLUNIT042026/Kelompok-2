import json
import hashlib
import math
import os
import re
import secrets
import sqlite3
import time
import uuid
from datetime import timedelta

from flask import Flask, current_app, g, jsonify, render_template, request, session
import psycopg
from psycopg.rows import dict_row
from werkzeug.security import check_password_hash, generate_password_hash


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

ADMIN_ROLES = ("owner", "admin")


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    configured_database = os.environ.get("DATABASE_URL")
    if configured_database and configured_database.startswith("postgres://"):
        configured_database = configured_database.replace("postgres://", "postgresql://", 1)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32),
        DATABASE=configured_database or os.path.join(app.instance_path, "canonian.sqlite"),
        SESSION_COOKIE_NAME="canonian_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("FLASK_SESSION_COOKIE_SECURE", "0") == "1",
        DEMO_MODE=os.environ.get("DEMO_MODE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    app.config["DATABASE_KIND"] = database_kind(app.config["DATABASE"])
    if app.config["DATABASE_KIND"] == "postgres" and not os.environ.get("FLASK_SECRET_KEY") and not app.testing:
        raise RuntimeError("FLASK_SECRET_KEY is required when using PostgreSQL.")

    db = connect_database(app.config["DATABASE"])
    try:
        schema_name = "schema_postgres.sql" if app.config["DATABASE_KIND"] == "postgres" else "schema.sql"
        seed_name = "seed_postgres.sql" if app.config["DATABASE_KIND"] == "postgres" else "seed.sql"
        with open(os.path.join(os.path.dirname(__file__), "database", schema_name), encoding="utf-8") as file:
            execute_script(db, file.read())
        migrate_schema(db, app.config["DATABASE_KIND"])
        with open(os.path.join(os.path.dirname(__file__), "database", seed_name), encoding="utf-8") as file:
            execute_script(db, file.read())
        ensure_demo_accounts(db)
        if app.config["DEMO_MODE"]:
            ensure_quick_demo_users(db)
        db.commit()
    finally:
        db.close()

    @app.before_request
    def protect_api():
        if "user_id" in session:
            session_id = session.get("auth_session_id", "")
            session_record = None
            if session_id:
                session_record = get_db().execute(
                    """
                    SELECT s.user_id, s.expires_at, s.revoked_at, u.role
                    FROM auth_sessions AS s JOIN users AS u ON u.id = s.user_id
                    WHERE s.token_hash = ?
                    """,
                    (hash_session_id(session_id),),
                ).fetchone()
            if (
                not session_record
                or session_record["user_id"] != session.get("user_id")
                or session_record["revoked_at"] is not None
                or session_record["expires_at"] <= int(time.time())
            ):
                session.clear()
            else:
                session["user_role"] = session_record["role"]

        if not request.path.startswith("/api/"):
            return None

        auth_routes = {
            "/api/auth/session",
            "/api/auth/register",
            "/api/auth/login",
            "/api/auth/logout",
            "/api/auth/demo",
        }
        if request.path == "/api/auth/logout" and "user_id" not in session:
            return api_error("Sesi masuk tidak ditemukan.", 401)
        if request.path not in auth_routes and "user_id" not in session:
            return api_error("Silakan masuk atau daftar untuk melanjutkan.", 401)
        if request.path.startswith("/api/admin/") and session.get("user_role") not in ADMIN_ROLES:
            return api_error("Akses khusus pemilik/admin.", 403)

        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            expected = session.get("_csrf_token", "")
            supplied = request.headers.get("X-CSRF-Token", "")
            if not expected or not secrets.compare_digest(expected, supplied):
                return api_error("Sesi keamanan tidak valid. Muat ulang halaman dan coba lagi.", 403)
        return None

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            authenticated="user_id" in session,
            user_name=session.get("user_name", ""),
            user_role=session.get("user_role", "buyer"),
            csrf_token=get_csrf_token(),
            demo_mode=current_app.config["DEMO_MODE"],
        )

    @app.get("/healthz")
    def healthcheck():
        get_db().execute("SELECT 1")
        return jsonify({"status": "ok"})

    @app.get("/api/auth/session")
    def auth_session():
        user_id = session.get("user_id")
        return jsonify({
            "user": {"id": user_id, "name": session.get("user_name")} if user_id else None,
            "csrf_token": get_csrf_token(),
        })

    @app.post("/api/auth/register")
    def register():
        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")
        name = str(payload.get("name", "")).strip()
        email = normalize_email(payload.get("email", ""))
        password = payload.get("password", "")
        if not 2 <= len(name) <= 80:
            return api_error("Nama harus berisi 2–80 karakter.")
        if not is_valid_email(email):
            return api_error("Masukkan alamat email yang valid.")
        if not isinstance(password, str) or not 8 <= len(password) <= 128:
            return api_error("Kata sandi harus berisi 8–128 karakter.")

        db = get_db()
        try:
            cursor = db.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?) RETURNING id, role",
                (name, email, generate_password_hash(password)),
            )
            user = cursor.fetchone()
            db.commit()
        except (sqlite3.IntegrityError, psycopg.IntegrityError):
            db.rollback()
            return api_error("Email sudah terdaftar. Silakan masuk.", 409)

        begin_user_session(user["id"], name, user["role"])
        return jsonify(auth_payload()), 201

    @app.post("/api/auth/login")
    def login():
        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")
        email = normalize_email(payload.get("email", ""))
        password = payload.get("password", "")
        if not is_valid_email(email) or not isinstance(password, str):
            return api_error("Email atau kata sandi tidak cocok.", 401)

        user = get_db().execute(
            "SELECT id, name, password_hash, role FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            return api_error("Email atau kata sandi tidak cocok.", 401)

        begin_user_session(user["id"], user["name"], user["role"])
        return jsonify(auth_payload())

    @app.post("/api/auth/demo")
    def demo_login():
        # Hanya aktif bila DEMO_MODE=1. Masuk tanpa kata sandi ke akun demo tetap.
        if not current_app.config["DEMO_MODE"]:
            return api_error("Mode demo tidak aktif.", 404)
        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")
        email = QUICK_DEMO_USERS.get(payload.get("role"))
        if not email:
            return api_error("Peran demo tidak dikenal.", 400)
        user = get_db().execute(
            "SELECT id, name, role FROM users WHERE email = ?", (email,)
        ).fetchone()
        if not user:
            return api_error("Akun demo belum tersedia.", 500)
        begin_user_session(user["id"], user["name"], user["role"])
        return jsonify(auth_payload())

    @app.post("/api/auth/logout")
    def logout():
        db = get_db()
        db.execute(
            """
            UPDATE auth_sessions SET revoked_at = ?
            WHERE token_hash = ? AND user_id = ? AND revoked_at IS NULL
            """,
            (int(time.time()), hash_session_id(session["auth_session_id"]), get_user_id()),
        )
        db.commit()
        session.clear()
        return jsonify({"ok": True, "csrf_token": get_csrf_token()})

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

    @app.get("/api/compare")
    def compare_products():
        raw_ids = request.args.get("ids", "")
        try:
            product_ids = list(dict.fromkeys(int(value) for value in raw_ids.split(",") if value))
        except ValueError:
            return api_error("ID kamera tidak valid.")
        if not 2 <= len(product_ids) <= 3:
            return api_error("Pilih dua atau tiga kamera untuk dibandingkan.")
        placeholders = ",".join("?" for _ in product_ids)
        rows = get_db().execute(
            PRODUCT_SELECT + f" WHERE p.id IN ({placeholders}) ORDER BY p.id",
            product_ids,
        ).fetchall()
        if len(rows) != len(product_ids):
            return api_error("Salah satu kamera tidak ditemukan.", 404)
        return jsonify([serialize_product(row) for row in rows])

    @app.post("/api/admin/products")
    def admin_add_product():
        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")

        def text(key, label, maximum):
            value = payload.get(key)
            value = value.strip() if isinstance(value, str) else ""
            if not value or len(value) > maximum:
                raise ValueError(f"{label} wajib diisi (maksimal {maximum} karakter).")
            return value

        def number(key, label, minimum, maximum, integer=False):
            value = payload.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{label} harus berupa angka.")
            if integer and value != int(value):
                raise ValueError(f"{label} harus berupa bilangan bulat.")
            if not minimum <= value <= maximum:
                raise ValueError(f"{label} harus antara {minimum} dan {maximum}.")
            return int(value) if integer else float(value)

        try:
            name = text("name", "Nama kamera", 80)
            brand = text("brand", "Merek", 60)
            category = payload.get("category")
            if category not in ("Mirrorless", "DSLR", "Pocket"):
                raise ValueError("Kategori harus Mirrorless, DSLR, atau Pocket.")
            description = text("description", "Deskripsi", 500)
            sensor = text("sensor", "Sensor", 40)
            video = text("video", "Video", 60)
            feature = text("feature", "Fitur unggulan", 100)
            resolution = number("resolution_mp", "Resolusi (MP)", 1, 300)
            price = number("price", "Harga", 1, 1_000_000_000, integer=True)
            stock = number("stock", "Stok", 0, 100_000, integer=True)
            iso_min = number("iso_min", "ISO minimum", 25, 1_000_000, integer=True)
            iso_max = number("iso_max", "ISO maksimum", 25, 10_000_000, integer=True)
            aperture_min = number("aperture_min", "Aperture terkecil (f/)", 0.7, 64)
            aperture_max = number("aperture_max", "Aperture terbesar (f/)", 0.7, 64)
        except ValueError as error:
            return api_error(str(error))
        if iso_min >= iso_max:
            return api_error("ISO minimum harus lebih kecil dari ISO maksimum.")
        if aperture_min >= aperture_max:
            return api_error("Aperture terkecil harus lebih kecil dari aperture terbesar.")

        base_slug = re.sub(r"[^a-z0-9]+", "-", f"{brand} {name}".casefold()).strip("-")[:70] or "kamera"
        shutters = json.dumps(["30s", "1s", "1/4s", "1/30s", "1/125s", "1/500s", "1/2000s"])
        db = get_db()
        for attempt in range(5):
            slug = base_slug if attempt == 0 else f"{base_slug}-{attempt + 1}"
            try:
                new_id = db.execute("SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM products").fetchone()["next_id"]
                db.execute(
                    """
                    INSERT INTO products
                        (id, slug, name, brand, category, description, sensor, resolution_mp, video, feature, price, stock)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (new_id, slug, name, brand, category, description, sensor, resolution, video, feature, price, stock),
                )
                db.execute(
                    """
                    INSERT INTO digital_twins
                        (product_id, iso_min, iso_max, aperture_min, aperture_max, shutter_speeds)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (new_id, iso_min, iso_max, aperture_min, aperture_max, shutters),
                )
                db.commit()
                return jsonify(serialize_product(get_product(new_id))), 201
            except (sqlite3.IntegrityError, psycopg.IntegrityError):
                db.rollback()
        return api_error("Gagal menyimpan kamera. Coba lagi.", 409)

    @app.get("/api/admin/dashboard")
    def admin_dashboard():
        db = get_db()
        summary = db.execute(
            """
            SELECT COUNT(*) AS order_count,
                   SUM(CASE WHEN status = 'diproses' THEN 1 ELSE 0 END) AS processing_count,
                   COALESCE(SUM(CASE WHEN status = 'diproses' THEN total ELSE 0 END), 0) AS sales_total
            FROM orders
            """
        ).fetchone()
        low_stock = db.execute(
            "SELECT id, name, category, stock FROM products WHERE stock <= ? ORDER BY stock, name",
            (5,),
        ).fetchall()
        recent_orders = db.execute(
            """
            SELECT o.id, o.recipient, o.total, o.status, o.created_at, u.email
            FROM orders AS o JOIN users AS u ON u.id = o.user_id
            ORDER BY o.created_at DESC, o.id DESC LIMIT 10
            """
        ).fetchall()
        return jsonify({
            "summary": {
                "order_count": summary["order_count"] or 0,
                "processing_count": summary["processing_count"] or 0,
                "sales_total": summary["sales_total"] or 0,
                "low_stock_count": len(low_stock),
            },
            "low_stock": [dict(row) for row in low_stock],
            "recent_orders": [dict(row) for row in recent_orders],
        })

    @app.get("/api/products/<int:product_id>")
    def product_detail(product_id):
        product = get_product(product_id)
        if not product:
            return api_error("Produk tidak ditemukan.", 404)
        return jsonify(serialize_product(product))

    @app.get("/api/products/<int:product_id>/reviews")
    def list_reviews(product_id):
        if not get_product(product_id):
            return api_error("Produk tidak ditemukan.", 404)
        db = get_db()
        reviews = db.execute(
            """
            SELECT r.id, r.rating, r.comment, r.created_at, u.name AS reviewer
            FROM product_reviews AS r JOIN users AS u ON u.id = r.user_id
            WHERE r.product_id = ? ORDER BY r.created_at DESC, r.id DESC
            """,
            (product_id,),
        ).fetchall()
        aggregate = db.execute(
            "SELECT AVG(rating) AS average_rating, COUNT(*) AS review_count FROM product_reviews WHERE product_id = ?",
            (product_id,),
        ).fetchone()
        eligible = db.execute(
            """
            SELECT 1 FROM orders AS o
            JOIN order_items AS oi ON oi.order_id = o.id
            WHERE o.user_id = ? AND oi.product_id = ? AND o.status = 'diproses'
            LIMIT 1
            """,
            (get_user_id(), product_id),
        ).fetchone()
        own_review = db.execute(
            "SELECT id FROM product_reviews WHERE user_id = ? AND product_id = ?",
            (get_user_id(), product_id),
        ).fetchone()
        return jsonify({
            "average_rating": round(aggregate["average_rating"], 1) if aggregate["average_rating"] is not None else None,
            "review_count": aggregate["review_count"],
            "items": [dict(row) for row in reviews],
            "eligible": bool(eligible) and not own_review,
        })

    @app.post("/api/products/<int:product_id>/reviews")
    def create_review(product_id):
        payload = json_payload()
        if payload is None:
            return api_error("Isi permintaan harus berupa objek JSON.")
        try:
            rating = payload.get("rating")
            if isinstance(rating, bool):
                raise ValueError
            rating = int(rating)
        except (TypeError, ValueError):
            return api_error("Rating harus berupa angka 1 sampai 5.")
        if not 1 <= rating <= 5:
            return api_error("Rating harus berupa angka 1 sampai 5.")
        comment = str(payload.get("comment", "")).strip()
        if not 3 <= len(comment) <= 500:
            return api_error("Ulasan harus berisi 3–500 karakter.")

        db = get_db()
        if not get_product(product_id):
            return api_error("Produk tidak ditemukan.", 404)
        purchased = db.execute(
            """
            SELECT 1 FROM orders AS o
            JOIN order_items AS oi ON oi.order_id = o.id
            WHERE o.user_id = ? AND oi.product_id = ? AND o.status = 'diproses'
            LIMIT 1
            """,
            (get_user_id(), product_id),
        ).fetchone()
        if not purchased:
            return api_error("Ulasan hanya tersedia untuk kamera yang sudah dibayar.", 403)
        try:
            db.execute(
                "INSERT INTO product_reviews (user_id, product_id, rating, comment) VALUES (?, ?, ?, ?)",
                (get_user_id(), product_id, rating, comment),
            )
            db.commit()
        except (sqlite3.IntegrityError, psycopg.IntegrityError):
            db.rollback()
            return api_error("Kamu sudah mengirim ulasan untuk kamera ini.", 409)
        return jsonify({"ok": True}), 201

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
            begin_write_transaction(db)
            rows = db.execute(
                """
                SELECT p.id, p.name, p.price, p.stock, c.quantity
                FROM cart_items AS c JOIN products AS p ON p.id = c.product_id
                WHERE c.cart_id = ? ORDER BY p.id
                """ + (" FOR UPDATE OF p" if current_app.config["DATABASE_KIND"] == "postgres" else ""),
                (cart_id,),
            ).fetchall()
            if not rows:
                return api_error("Keranjang masih kosong.")
            if any(row["quantity"] > row["stock"] for row in rows):
                return api_error("Stok produk berubah. Periksa kembali keranjang.", 409)

            subtotal = sum(row["price"] * row["quantity"] for row in rows)
            shipping_cost = SHIPPING_OPTIONS[shipping]
            order_id = f"CC-{uuid.uuid4().hex[:10].upper()}"
            user_id = get_user_id()
            db.execute(
                """
                INSERT INTO orders
                    (id, user_id, cart_id, recipient, phone, address, city, shipping,
                     shipping_cost, subtotal, total, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'menunggu_pembayaran')
                """,
                (order_id, user_id, cart_id, name, phone, address, city, shipping,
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
                user_id,
                cart_id,
                order_id,
                "Pesanan dibuat",
                f"Pesanan {order_id} siap dibayar dengan total {format_rupiah(subtotal + shipping_cost)}.",
            )
        session["active_order_id"] = order_id
        return jsonify(order_snapshot(order_id, cart_id, user_id)), 201

    @app.get("/api/orders/<order_id>")
    def get_order(order_id):
        order = order_snapshot(order_id, get_cart_id(), get_user_id())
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
        user_id = get_user_id()
        db = get_db()
        with db:
            begin_write_transaction(db)
            order = db.execute(
                "SELECT * FROM orders WHERE id = ? AND cart_id = ? AND user_id = ?",
                (order_id, cart_id, user_id),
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
                        "SELECT stock FROM products WHERE id = ?" + (
                            " FOR UPDATE" if current_app.config["DATABASE_KIND"] == "postgres" else ""
                        ),
                        (item["product_id"],),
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
            add_notification(db, user_id, cart_id, order_id, "Status pembayaran diperbarui", message)
        return jsonify(order_snapshot(order_id, cart_id, user_id))

    @app.get("/api/notifications")
    def notifications():
        rows = get_db().execute(
            """
            SELECT id, order_id, title, message, is_read, created_at
            FROM notifications WHERE user_id = ? AND cart_id = ?
            ORDER BY id DESC LIMIT 20
            """,
            (get_user_id(), get_cart_id()),
        ).fetchall()
        return jsonify({
            "items": [dict(row) for row in rows],
            "unread": sum(not row["is_read"] for row in rows),
        })

    @app.post("/api/notifications/read")
    def mark_notifications_read():
        db = get_db()
        db.execute(
            "UPDATE notifications SET is_read = 1 WHERE user_id = ? AND cart_id = ?",
            (get_user_id(), get_cart_id()),
        )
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
        g.db = connect_database(
            current_app.config["DATABASE"],
            current_app.config["DATABASE_KIND"],
        )
    return g.db


class PostgresDatabase:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, parameters=()):
        return self.connection.execute(query.replace("?", "%s"), parameters)

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exception_type, _exception, _traceback):
        if exception_type is None:
            self.commit()
        else:
            self.rollback()


def database_kind(database):
    return "postgres" if database.startswith(("postgres://", "postgresql://")) else "sqlite"


def connect_database(database, kind=None):
    kind = kind or database_kind(database)
    if kind == "postgres":
        return PostgresDatabase(psycopg.connect(database, row_factory=dict_row))
    connection = sqlite3.connect(database, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def execute_script(db, script):
    for statement in script.split(";"):
        statement = statement.strip()
        if statement:
            db.execute(statement)


def begin_write_transaction(db):
    if current_app.config["DATABASE_KIND"] == "postgres":
        db.execute("BEGIN")
    else:
        db.execute("BEGIN IMMEDIATE")


def json_payload():
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def migrate_schema(db, kind="sqlite"):
    migrations = {
        "users": "role TEXT NOT NULL DEFAULT 'buyer'",
        "orders": "user_id INTEGER REFERENCES users(id)",
        "notifications": "user_id INTEGER REFERENCES users(id)",
    }
    for table, definition in migrations.items():
        if kind == "postgres":
            columns = {
                row["column_name"]
                for row in db.execute(
                    """
                    SELECT column_name FROM information_schema.columns
                    WHERE table_schema = current_schema() AND table_name = ?
                    """,
                    (table,),
                )
            }
        else:
            columns = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
        column_name = definition.split()[0]
        if column_name not in columns:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {definition}")
    db.execute("CREATE INDEX IF NOT EXISTS idx_orders_user_id ON orders(user_id)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_notifications_user_id ON notifications(user_id)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_auth_sessions_user_id ON auth_sessions(user_id)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_reviews_product_id ON product_reviews(product_id)")


QUICK_DEMO_USERS = {
    "customer": "demo-customer@canonian.test",
    "admin": "demo-admin@canonian.test",
}


def ensure_quick_demo_users(db):
    """Akun demo untuk tombol masuk satu klik. Kata sandinya acak dan tidak diketahui siapa pun,
    jadi akun ini hanya bisa dimasuki lewat /api/auth/demo saat DEMO_MODE=1."""
    for role, email, name, db_role in (
        ("customer", QUICK_DEMO_USERS["customer"], "Demo Customer", "buyer"),
        ("admin", QUICK_DEMO_USERS["admin"], "Demo Admin", "owner"),
    ):
        db.execute(
            """
            INSERT INTO users (name, email, password_hash, role)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET
                name = excluded.name,
                password_hash = excluded.password_hash,
                role = excluded.role
            """,
            (name, email, generate_password_hash(secrets.token_urlsafe(32)), db_role),
        )


def ensure_demo_accounts(db):
    accounts = (
        ("DEMO_OWNER_EMAIL", "DEMO_OWNER_PASSWORD", "owner", "Demo Owner", 16),
        ("DEMO_BUYER_EMAIL", "DEMO_BUYER_PASSWORD", "buyer", "Demo Buyer", 12),
    )
    configured = []
    for email_key, password_key, role, name, minimum_password_length in accounts:
        email_value = os.environ.get(email_key, "").strip()
        password = os.environ.get(password_key, "")
        if bool(email_value) != bool(password):
            raise RuntimeError(f"Configure both {email_key} and {password_key}, or neither.")
        if not email_value:
            continue
        email = normalize_email(email_value)
        if not is_valid_email(email):
            raise RuntimeError(f"{email_key} must contain a valid email address.")
        if len(password) < minimum_password_length or len(password) > 128:
            raise RuntimeError(
                f"{password_key} must contain {minimum_password_length}–128 characters."
            )
        configured.append((email, password, role, name))
    if len(configured) == 2 and configured[0][0] == configured[1][0]:
        raise RuntimeError("Demo owner and buyer accounts must use different email addresses.")

    for email, password, role, name in configured:
        db.execute(
            """
            INSERT INTO users (name, email, password_hash, role)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET
                name = excluded.name,
                password_hash = excluded.password_hash,
                role = excluded.role
            """,
            (name, email, generate_password_hash(password), role),
        )


def normalize_email(value):
    return value.strip().casefold() if isinstance(value, str) else ""


def is_valid_email(email):
    if not email or len(email) > 254 or any(char.isspace() for char in email):
        return False
    local, separator, domain = email.partition("@")
    if not separator or not local or len(local) > 64 or local.startswith(".") or local.endswith(".") or ".." in local:
        return False
    if not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+", local, re.IGNORECASE):
        return False
    labels = domain.split(".")
    return len(labels) >= 2 and all(
        0 < len(label) <= 63
        and re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", label, re.IGNORECASE)
        for label in labels
    )


def get_csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


def begin_user_session(user_id, name, role):
    session.clear()
    session.permanent = True
    session_id = secrets.token_urlsafe(32)
    now = int(time.time())
    expires_at = now + int(current_app.permanent_session_lifetime.total_seconds())
    db = get_db()
    db.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now,))
    db.execute(
        "INSERT INTO auth_sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (hash_session_id(session_id), user_id, expires_at),
    )
    db.commit()
    session["user_id"] = user_id
    session["user_name"] = name
    session["user_role"] = role
    session["auth_session_id"] = session_id
    get_csrf_token()


def auth_payload():
    return {
        "user": {"id": get_user_id(), "name": session["user_name"], "role": session["user_role"]},
        "csrf_token": get_csrf_token(),
    }


def get_user_id():
    return session.get("user_id")


def hash_session_id(session_id):
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()


def get_cart_id():
    return f"account:{get_user_id()}"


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


def order_snapshot(order_id, cart_id, user_id):
    db = get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id = ? AND cart_id = ? AND user_id = ?",
        (order_id, cart_id, user_id),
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


def add_notification(db, user_id, cart_id, order_id, title, message):
    db.execute(
        """
        INSERT INTO notifications (user_id, cart_id, order_id, title, message)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, cart_id, order_id, title, message),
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
    host = os.environ.get("APP_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    if host in ("0.0.0.0", "::"):
        print(f"\nMode jaringan lokal aktif. Dari laptop lain buka: http://<IP-laptop-ini>:{port}\n")
    app.run(host=host, port=port, debug=False, threaded=True)
