import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from app import create_app


class SprintFourFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "DATABASE": os.path.join(self.temp_dir.name, "test.sqlite"),
        })
        self.client = self.app.test_client()
        self.client.get("/")
        self.register_user(self.client, "Pembeli Demo", "pembeli@example.test", "password-demo")

    def tearDown(self):
        self.temp_dir.cleanup()

    def request_json(self, client, method, path, payload=None, include_csrf=True):
        headers = {}
        if include_csrf:
            with client.session_transaction() as browser_session:
                token = browser_session.get("_csrf_token")
            if token:
                headers["X-CSRF-Token"] = token
        return client.open(path, method=method, json=payload, headers=headers)

    def register_user(self, client, name, email, password):
        client.get("/")
        return self.request_json(client, "POST", "/api/auth/register", {
            "name": name,
            "email": email,
            "password": password,
        })

    def checkout_order(self, client=None):
        client = client or self.client
        self.request_json(client, "POST", "/api/cart/items", {"product_id": 1, "quantity": 2})
        response = self.request_json(client, "POST", "/api/checkout", {
            "name": "Pembeli Demo",
            "phone": "081234567890",
            "address": "Jalan Contoh Nomor 10",
            "city": "Bandung",
            "shipping": "Reguler",
        })
        self.assertEqual(response.status_code, 201)
        return response.get_json()

    def test_auth_screen_and_shop_api_require_login(self):
        client = self.app.test_client()
        page = client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Masuk", page.data)
        self.assertIn(b"Daftar", page.data)
        self.assertNotIn(b"Lensa Kawan M1", page.data)
        self.assertEqual(client.get("/api/auth/session").get_json()["user"], None)
        self.assertEqual(client.get("/api/products").status_code, 401)
        self.assertEqual(client.get("/api/cart").status_code, 401)
        self.assertEqual(client.get("/api/notifications").status_code, 401)
        denied = self.request_json(client, "POST", "/api/cart/items", {"product_id": 1})
        self.assertEqual(denied.status_code, 401)

    def test_compare_requires_two_or_three_existing_cameras(self):
        comparison = self.client.get("/api/compare?ids=1,2")
        too_few = self.client.get("/api/compare?ids=1")
        too_many = self.client.get("/api/compare?ids=1,2,3,4")
        missing = self.client.get("/api/compare?ids=1,99")
        self.assertEqual(comparison.status_code, 200)
        self.assertEqual([product["id"] for product in comparison.get_json()], [1, 2])
        self.assertEqual(too_few.status_code, 400)
        self.assertEqual(too_many.status_code, 400)
        self.assertEqual(missing.status_code, 404)

    def test_owner_dashboard_is_server_side_role_protected(self):
        self.assertEqual(self.client.get("/api/admin/dashboard").status_code, 403)
        with patch.dict(os.environ, {
            "DEMO_OWNER_EMAIL": "owner@example.test",
            "DEMO_OWNER_PASSWORD": "owner-password-long-enough",
        }):
            owner_app = create_app({
                "TESTING": True,
                "SECRET_KEY": "owner-test-key",
                "DATABASE": os.path.join(self.temp_dir.name, "owner.sqlite"),
            })
        owner_client = owner_app.test_client()
        owner_client.get("/")
        login = self.request_json(owner_client, "POST", "/api/auth/login", {
            "email": "owner@example.test",
            "password": "owner-password-long-enough",
        })
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.get_json()["user"]["role"], "owner")
        self.assertEqual(owner_client.get("/api/admin/dashboard").status_code, 200)
        self.assertIn(b"admin-view", owner_client.get("/").data)

    def test_demo_owner_credentials_are_validated_and_hashed(self):
        db_path = os.path.join(self.temp_dir.name, "demo-owner.sqlite")
        with patch.dict(os.environ, {
            "DEMO_OWNER_EMAIL": "owner@example.test",
            "DEMO_OWNER_PASSWORD": "owner-password-long-enough",
        }):
            create_app({
                "TESTING": True,
                "SECRET_KEY": "owner-test-key",
                "DATABASE": db_path,
            })
        db = sqlite3.connect(db_path)
        try:
            row = db.execute(
                "SELECT role, password_hash FROM users WHERE email = ?",
                ("owner@example.test",),
            ).fetchone()
        finally:
            db.close()
        self.assertEqual(row[0], "owner")
        self.assertNotEqual(row[1], "owner-password-long-enough")
        self.assertTrue(row[1].startswith("scrypt:"))

    def test_review_requires_paid_purchase_and_allows_only_one(self):
        product_url = "/api/products/1/reviews"
        self.assertEqual(self.client.get(product_url).get_json()["eligible"], False)
        denied = self.request_json(self.client, "POST", product_url, {
            "rating": 5, "comment": "Kamera bagus untuk belajar.",
        })
        self.assertEqual(denied.status_code, 403)

        order = self.checkout_order()
        payment = self.request_json(self.client, "POST", f"/api/orders/{order['id']}/pay", {
            "method": "QRIS", "outcome": "success",
        })
        self.assertEqual(payment.status_code, 200)
        self.assertTrue(self.client.get(product_url).get_json()["eligible"])

        review = self.request_json(self.client, "POST", product_url, {
            "rating": 5, "comment": "Kamera bagus untuk belajar.",
        })
        duplicate = self.request_json(self.client, "POST", product_url, {
            "rating": 4, "comment": "Ulasan kedua tidak boleh masuk.",
        })
        reviews = self.client.get(product_url).get_json()
        self.assertEqual(review.status_code, 201)
        self.assertEqual(duplicate.status_code, 409)
        self.assertFalse(reviews["eligible"])
        self.assertEqual(reviews["review_count"], 1)
        self.assertEqual(reviews["average_rating"], 5.0)

    def test_healthcheck_is_ready(self):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok"})

    def test_registration_validates_email_duplicate_and_hashes_password(self):
        client = self.app.test_client()
        response = self.register_user(client, "Akun Baru", "Baru@Example.test", "secret-password")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["user"]["name"], "Akun Baru")

        db = sqlite3.connect(self.app.config["DATABASE"])
        try:
            password_hash = db.execute(
                "SELECT password_hash FROM users WHERE email = ?",
                ("baru@example.test",),
            ).fetchone()[0]
        finally:
            db.close()
        self.assertNotEqual(password_hash, "secret-password")
        self.assertTrue(password_hash.startswith("scrypt:"))

        duplicate = self.request_json(client, "POST", "/api/auth/register", {
            "name": "Nama Lain",
            "email": "BARU@example.test",
            "password": "another-password",
        })
        invalid_email = self.request_json(client, "POST", "/api/auth/register", {
            "name": "Email Salah",
            "email": "bukan-email",
            "password": "secret-password",
        })
        weak_password = self.request_json(client, "POST", "/api/auth/register", {
            "name": "Kata Sandi",
            "email": "weak@example.test",
            "password": "short",
        })
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(invalid_email.status_code, 400)
        self.assertEqual(weak_password.status_code, 400)

    def test_login_logout_and_csrf_protection(self):
        client = self.app.test_client()
        client.get("/")
        no_csrf = self.request_json(
            client, "POST", "/api/auth/login",
            {"email": "pembeli@example.test", "password": "password-demo"},
            include_csrf=False,
        )
        self.assertEqual(no_csrf.status_code, 403)

        with client.session_transaction() as browser_session:
            pre_login_csrf = browser_session["_csrf_token"]
        wrong_password = self.request_json(client, "POST", "/api/auth/login", {
            "email": "pembeli@example.test",
            "password": "wrong-password",
        })
        self.assertEqual(wrong_password.status_code, 401)
        login = self.request_json(client, "POST", "/api/auth/login", {
            "email": "PEMBELI@example.test",
            "password": "password-demo",
        })
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.get_json()["user"]["name"], "Pembeli Demo")
        session_cookie = login.headers["Set-Cookie"]
        replay_cookie = client.get_cookie(self.app.config["SESSION_COOKIE_NAME"]).value
        self.assertIn("HttpOnly", session_cookie)
        self.assertIn("SameSite=Lax", session_cookie)
        self.assertIn("Expires=", session_cookie)
        stale_csrf = client.post(
            "/api/cart/items",
            json={"product_id": 1},
            headers={"X-CSRF-Token": pre_login_csrf},
        )
        self.assertEqual(stale_csrf.status_code, 403)
        self.assertEqual(client.get("/api/products").status_code, 200)

        logout = self.request_json(client, "POST", "/api/auth/logout", {})
        self.assertEqual(logout.status_code, 200)
        self.assertEqual(client.get("/api/products").status_code, 401)
        self.assertEqual(client.get("/api/cart").status_code, 401)
        client.set_cookie(self.app.config["SESSION_COOKIE_NAME"], replay_cookie)
        self.assertEqual(client.get("/api/products").status_code, 401)

    def test_homepage_and_frontend_assets_are_served(self):
        page = self.client.get("/")
        javascript = self.client.get("/static/app.js")
        stylesheet = self.client.get("/static/styles.css")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Jelajahi koleksi", page.data)
        self.assertEqual(javascript.status_code, 200)
        self.assertIn(b"setupViewer", javascript.data)
        self.assertEqual(stylesheet.status_code, 200)
        javascript.close()
        stylesheet.close()

    def test_simulator_checks_camera_limits(self):
        valid = self.request_json(self.client, "POST", "/api/products/1/simulate", {
            "iso": 100, "aperture": 5.6, "shutter": "1/125s",
        })
        invalid = self.request_json(self.client, "POST", "/api/products/1/simulate", {
            "iso": 99999, "aperture": 5.6, "shutter": "1/125s",
        })
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.get_json()["exposure"], "Seimbang")
        self.assertEqual(invalid.status_code, 400)

    def test_successful_payment_decrements_stock_and_notifies(self):
        order = self.checkout_order()
        payment = self.request_json(self.client, "POST", f"/api/orders/{order['id']}/pay", {
            "method": "QRIS", "outcome": "success",
        })
        self.assertEqual(payment.status_code, 200)
        self.assertEqual(payment.get_json()["status"], "diproses")
        self.assertEqual(payment.get_json()["payment"]["status"], "sukses")
        product = self.client.get("/api/products/1").get_json()
        self.assertEqual(product["stock"], 6)
        notifications = self.client.get("/api/notifications").get_json()
        self.assertEqual(notifications["unread"], 2)

    def test_failed_payment_keeps_stock_and_can_be_retried(self):
        order = self.checkout_order()
        failed = self.request_json(self.client, "POST", f"/api/orders/{order['id']}/pay", {
            "method": "DANA", "outcome": "failure",
        }).get_json()
        self.assertEqual(failed["status"], "pembayaran_gagal")
        self.assertEqual(self.client.get("/api/products/1").get_json()["stock"], 8)

        paid = self.request_json(self.client, "POST", f"/api/orders/{order['id']}/pay", {
            "method": "Transfer Bank", "outcome": "success",
        }).get_json()
        self.assertEqual(paid["status"], "diproses")
        self.assertEqual(paid["payment"]["attempt_count"], 2)
        self.assertEqual(self.client.get("/api/products/1").get_json()["stock"], 6)

    def test_payment_rechecks_stock_after_checkout(self):
        first_order = self.checkout_order()
        second_client = self.app.test_client()
        self.register_user(second_client, "Pembeli Kedua", "kedua@example.test", "password-kedua")
        self.request_json(second_client, "POST", "/api/cart/items", {"product_id": 1, "quantity": 8})
        second_order = self.request_json(second_client, "POST", "/api/checkout", {
            "name": "Pembeli Kedua",
            "phone": "081234567891",
            "address": "Jalan Contoh Nomor 11",
            "city": "Bandung",
            "shipping": "Reguler",
        }).get_json()
        second_payment = self.request_json(second_client, "POST", f"/api/orders/{second_order['id']}/pay", {
            "method": "QRIS", "outcome": "success",
        })
        self.assertEqual(second_payment.status_code, 200)

        first_payment = self.request_json(self.client, "POST", f"/api/orders/{first_order['id']}/pay", {
            "method": "QRIS", "outcome": "success",
        })
        self.assertEqual(first_payment.status_code, 409)
        self.assertEqual(self.client.get("/api/products/1").get_json()["stock"], 0)

    def test_cart_and_orders_are_scoped_to_account(self):
        order = self.checkout_order()
        other_client = self.app.test_client()
        self.register_user(other_client, "Pengguna Lain", "lain@example.test", "password-lain")
        self.assertEqual(other_client.get("/api/cart").get_json()["items"], [])
        self.assertEqual(other_client.get(f"/api/orders/{order['id']}").status_code, 404)
        self.assertEqual(other_client.get("/api/notifications").get_json()["items"], [])

    def test_existing_database_gets_auth_owner_columns(self):
        legacy_path = os.path.join(self.temp_dir.name, "legacy.sqlite")
        legacy_db = sqlite3.connect(legacy_path)
        legacy_db.executescript("""
            CREATE TABLE orders (id TEXT PRIMARY KEY, cart_id TEXT NOT NULL);
            CREATE TABLE notifications (
                id INTEGER PRIMARY KEY,
                cart_id TEXT NOT NULL,
                order_id TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)
        legacy_db.close()
        create_app({
            "TESTING": True,
            "SECRET_KEY": "migration-test",
            "DATABASE": legacy_path,
        })
        migrated_db = sqlite3.connect(legacy_path)
        try:
            orders_columns = {row[1] for row in migrated_db.execute("PRAGMA table_info(orders)")}
            notification_columns = {
                row[1] for row in migrated_db.execute("PRAGMA table_info(notifications)")
            }
        finally:
            migrated_db.close()
        self.assertIn("user_id", orders_columns)
        self.assertIn("user_id", notification_columns)

    def test_checkout_rejects_empty_cart(self):
        response = self.request_json(self.client, "POST", "/api/checkout", {
            "name": "Pembeli Demo",
            "phone": "081234567890",
            "address": "Jalan Contoh Nomor 10",
            "city": "Bandung",
            "shipping": "Reguler",
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("kosong", response.get_json()["error"])


class QuickDemoLoginTests(unittest.TestCase):
    def make_client(self, demo_mode):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        app = create_app({
            "TESTING": True, "SECRET_KEY": "test-key", "DEMO_MODE": demo_mode,
            "DATABASE": os.path.join(self.temp_dir.name, "demo.sqlite"),
        })
        client = app.test_client()
        html = client.get("/").get_data(as_text=True)
        with client.session_transaction() as s:
            token = s["_csrf_token"]
        return client, token, html

    def test_demo_buttons_and_login_when_enabled(self):
        client, token, html = self.make_client(True)
        self.assertIn("data-demo-role", html)
        for role, expected in (("customer", "buyer"), ("admin", "owner")):
            client, token, _ = self.make_client(True)
            r = client.post("/api/auth/demo", json={"role": role}, headers={"X-CSRF-Token": token})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.get_json()["user"]["role"], expected)
            dash = client.get("/api/admin/dashboard")
            self.assertEqual(dash.status_code, 200 if expected == "owner" else 403)

    def test_demo_login_disabled_by_default(self):
        client, token, html = self.make_client(False)
        self.assertNotIn("data-demo-role", html)
        r = client.post("/api/auth/demo", json={"role": "admin"}, headers={"X-CSRF-Token": token})
        self.assertEqual(r.status_code, 404)

    def test_demo_login_requires_csrf_and_known_role(self):
        client, token, _ = self.make_client(True)
        self.assertEqual(client.post("/api/auth/demo", json={"role": "admin"}).status_code, 403)
        r = client.post("/api/auth/demo", json={"role": "owner"}, headers={"X-CSRF-Token": token})
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()


class AdminAddProductTests(unittest.TestCase):
    PAYLOAD = {
        "name": "EOS R50", "brand": "Canon", "category": "Mirrorless", "description": "Kamera contoh.",
        "sensor": "APS-C", "resolution_mp": 24.2, "video": "4K 30 fps", "feature": "AF cepat",
        "price": 11000000, "stock": 6, "iso_min": 100, "iso_max": 32000, "aperture_min": 1.8, "aperture_max": 22,
    }

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.app = create_app({"TESTING": True, "SECRET_KEY": "k", "DEMO_MODE": True,
                               "DATABASE": os.path.join(self.temp_dir.name, "a.sqlite")})

    def login(self, role):
        client = self.app.test_client()
        client.get("/")
        with client.session_transaction() as s:
            token = s["_csrf_token"]
        client.post("/api/auth/demo", json={"role": role}, headers={"X-CSRF-Token": token})
        with client.session_transaction() as s:
            token = s["_csrf_token"]
        return client, {"X-CSRF-Token": token}

    def test_admin_can_add_camera_with_working_twin(self):
        client, headers = self.login("admin")
        r = client.post("/api/admin/products", json=self.PAYLOAD, headers=headers)
        self.assertEqual(r.status_code, 201)
        product = r.get_json()
        self.assertEqual(product["id"], 4)
        self.assertEqual(product["twin"]["iso_max"], 32000)
        self.assertEqual(len(client.get("/api/products").get_json()), 4)
        sim = client.post(f"/api/products/{product['id']}/simulate",
                          json={"iso": 400, "aperture": 5.6, "shutter": "1/125s"}, headers=headers)
        self.assertEqual(sim.status_code, 200)
        again = client.post("/api/admin/products", json=self.PAYLOAD, headers=headers)
        self.assertEqual(again.status_code, 201)
        self.assertNotEqual(again.get_json()["slug"], product["slug"])

    def test_customer_cannot_add_and_bad_input_rejected(self):
        client, headers = self.login("customer")
        self.assertEqual(client.post("/api/admin/products", json=self.PAYLOAD, headers=headers).status_code, 403)
        client, headers = self.login("admin")
        for change in ({"price": -5}, {"category": "Action"}, {"iso_min": 500, "iso_max": 100}, {"name": ""}):
            r = client.post("/api/admin/products", json={**self.PAYLOAD, **change}, headers=headers)
            self.assertEqual(r.status_code, 400, change)
