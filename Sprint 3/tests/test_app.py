import os
import tempfile
import unittest

from app import create_app


class SprintThreeFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "DATABASE": os.path.join(self.temp_dir.name, "test.sqlite"),
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def checkout_order(self):
        self.client.post("/api/cart/items", json={"product_id": 1, "quantity": 2})
        response = self.client.post("/api/checkout", json={
            "name": "Pembeli Demo",
            "phone": "081234567890",
            "address": "Jalan Contoh Nomor 10",
            "city": "Bandung",
            "shipping": "Reguler",
        })
        self.assertEqual(response.status_code, 201)
        return response.get_json()

    def test_seed_catalog_and_category_filter(self):
        response = self.client.get("/api/products?category=Pocket")
        self.assertEqual(response.status_code, 200)
        products = response.get_json()
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0]["category"], "Pocket")
        self.assertEqual(products[0]["brand"], "Saku Visual")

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
        valid = self.client.post("/api/products/1/simulate", json={
            "iso": 100, "aperture": 5.6, "shutter": "1/125s",
        })
        invalid = self.client.post("/api/products/1/simulate", json={
            "iso": 99999, "aperture": 5.6, "shutter": "1/125s",
        })
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.get_json()["exposure"], "Seimbang")
        self.assertEqual(invalid.status_code, 400)

    def test_successful_payment_decrements_stock_and_notifies(self):
        order = self.checkout_order()
        payment = self.client.post(f"/api/orders/{order['id']}/pay", json={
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
        failed = self.client.post(f"/api/orders/{order['id']}/pay", json={
            "method": "DANA", "outcome": "failure",
        }).get_json()
        self.assertEqual(failed["status"], "pembayaran_gagal")
        self.assertEqual(self.client.get("/api/products/1").get_json()["stock"], 8)

        paid = self.client.post(f"/api/orders/{order['id']}/pay", json={
            "method": "Transfer Bank", "outcome": "success",
        }).get_json()
        self.assertEqual(paid["status"], "diproses")
        self.assertEqual(paid["payment"]["attempt_count"], 2)
        self.assertEqual(self.client.get("/api/products/1").get_json()["stock"], 6)

    def test_payment_rechecks_stock_after_checkout(self):
        first_order = self.checkout_order()
        second_client = self.app.test_client()
        second_client.post("/api/cart/items", json={"product_id": 1, "quantity": 8})
        second_order = second_client.post("/api/checkout", json={
            "name": "Pembeli Kedua",
            "phone": "081234567891",
            "address": "Jalan Contoh Nomor 11",
            "city": "Bandung",
            "shipping": "Reguler",
        }).get_json()
        second_payment = second_client.post(f"/api/orders/{second_order['id']}/pay", json={
            "method": "QRIS", "outcome": "success",
        })
        self.assertEqual(second_payment.status_code, 200)

        first_payment = self.client.post(f"/api/orders/{first_order['id']}/pay", json={
            "method": "QRIS", "outcome": "success",
        })
        self.assertEqual(first_payment.status_code, 409)
        self.assertEqual(self.client.get("/api/products/1").get_json()["stock"], 0)

    def test_checkout_rejects_empty_cart(self):
        response = self.client.post("/api/checkout", json={
            "name": "Pembeli Demo",
            "phone": "081234567890",
            "address": "Jalan Contoh Nomor 10",
            "city": "Bandung",
            "shipping": "Reguler",
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("kosong", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
