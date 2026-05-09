from pathlib import Path
from decimal import Decimal

from django.core.management import call_command
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.test import TestCase
from rest_framework.authtoken.models import Token

from inventory.models import Order, Payment, Product
from inventory.roles import ROLE_ADMIN, ROLE_SELLER, assign_role
from inventory.services.excel_importer import parse_inventory_excel


FIXTURE_PATH = Path(r"C:\Users\ASUS\Downloads\Inventario CONFIA a 24 de Agosto.xlsx")


class InventoryExcelImportTests(TestCase):
    def login_customer(self, username="cliente"):
        user_model = get_user_model()
        user = user_model.objects.create_user(username, f"{username}@test.local", "cliente123")
        self.client.force_login(user)
        return user

    def test_parse_real_excel_counts(self):
        rows = parse_inventory_excel(FIXTURE_PATH)

        self.assertEqual(len(rows), 505)
        self.assertEqual(sum(1 for row in rows if row.stock_total > 0), 277)
        self.assertEqual(sum(1 for row in rows if row.stock_total == 0), 228)
        self.assertEqual(sum(1 for row in rows if row.price <= 0), 122)

    def test_import_command_loads_products(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))

        self.assertEqual(Product.objects.count(), 505)
        self.assertEqual(Product.objects.filter(stock_total=0, active=False).count(), 228)
        self.assertEqual(Product.objects.filter(price_is_estimated=True).count(), 122)
        self.assertEqual(
            Product.objects.filter(active=True, available_for_sale=True, stock_total__gt=0).count(),
            277,
        )

    def test_create_web_order_discounts_stock(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        self.login_customer()
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        starting_stock = product.stock_total

        response = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Test",
                "phone": "70000000",
                "email": "cliente@test.local",
                "address": "Santa Cruz",
                "items": [{"product_id": product.id, "quantity": 1}],
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        product.refresh_from_db()
        self.assertEqual(product.stock_total, starting_stock - 1)
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertEqual(order.payment.qr_reference, f"TUMOMITO-{order.id:06d}")
        self.assertEqual(order.sale_code, f"NV-{order.id:06d}")

    def test_warranty_adds_ten_percent_for_products_over_500(self):
        self.login_customer()
        product = Product.objects.create(
            code="GAR-001",
            name="Televisor Demo Garantia",
            provider_brand="Demo",
            category="Televisores",
            subcategory="Smart TV",
            price=Decimal("1000.00"),
            stock_total=4,
            active=True,
            available_for_sale=True,
            source_sheet="Test",
        )

        response = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Garantia",
                "phone": "70000008",
                "items": [{"product_id": product.id, "quantity": 2, "warranty_selected": True}],
                "fulfillment_method": "pickup",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(id=response.json()["id"])
        item = order.items.get()
        self.assertTrue(item.warranty_selected)
        self.assertEqual(item.warranty_unit_price, Decimal("100.00"))
        self.assertEqual(item.warranty_total, Decimal("200.00"))
        self.assertEqual(item.line_total, Decimal("2200.00"))
        self.assertEqual(order.subtotal, Decimal("2200.00"))

    def test_public_order_endpoint_works_with_admin_session_cookie(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        user_model = get_user_model()
        admin = user_model.objects.create_superuser("admin-test", "admin@test.local", "admin123")
        client = Client(enforce_csrf_checks=True)
        client.force_login(admin)

        response = client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Con Sesion",
                "phone": "70000009",
                "items": [{"product_id": product.id, "quantity": 1}],
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)

    def test_logged_customer_order_is_linked_to_profile(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        user_model = get_user_model()
        user = user_model.objects.create_user("cliente-test", "cliente@test.local", "cliente123")
        client = Client()
        client.force_login(user)

        response = client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Perfil",
                "phone": "70000012",
                "email": "cliente@test.local",
                "items": [{"product_id": product.id, "quantity": 1}],
                "fulfillment_method": "pickup",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Order.objects.get(id=response.json()["id"]).customer.user, user)

    def test_delivery_order_adds_fee_and_reserves_slot(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        self.login_customer()
        products = list(Product.objects.filter(available_for_sale=True, stock_total__gt=0)[:2])
        slot = self.client.get("/api/delivery/slots/").json()["slots"][0]["value"]

        response = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Delivery",
                "phone": "70000010",
                "items": [{"product_id": products[0].id, "quantity": 1}],
                "fulfillment_method": "delivery",
                "delivery_place_name": "Ventura Mall",
                "delivery_address": "Ventura Mall, Santa Cruz",
                "delivery_latitude": "-17.754760012345",
                "delivery_longitude": "-63.199540098765",
                "delivery_scheduled_at": slot,
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(id=response.json()["id"])
        self.assertEqual(order.fulfillment_method, Order.FULFILLMENT_DELIVERY)
        self.assertGreater(order.delivery_fee, 0)
        self.assertGreater(order.total, order.subtotal)

        blocked = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Delivery 2",
                "phone": "70000011",
                "items": [{"product_id": products[1].id, "quantity": 1}],
                "fulfillment_method": "delivery",
                "delivery_place_name": "Ventura Mall",
                "delivery_address": "Ventura Mall, Santa Cruz",
                "delivery_latitude": "-17.7547600",
                "delivery_longitude": "-63.1995400",
                "delivery_scheduled_at": slot,
            },
            content_type="application/json",
        )

        self.assertEqual(blocked.status_code, 400)

    def test_web_pages_render(self):
        self.assertEqual(self.client.get("/tienda/").status_code, 200)
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.client.get("/pedidos/").status_code, 302)
        user_model = get_user_model()
        admin = user_model.objects.create_superuser("admin-page", "admin-page@test.local", "admin123")
        self.client.force_login(admin)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_business_summary_includes_order_metrics(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        self.login_customer()
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Resumen",
                "phone": "70000013",
                "items": [{"product_id": product.id, "quantity": 1}],
                "fulfillment_method": "pickup",
            },
            content_type="application/json",
        )

        user_model = get_user_model()
        admin = user_model.objects.create_superuser("admin-summary", "admin-summary@test.local", "admin123")
        self.client.force_login(admin)
        response = self.client.get("/api/business/summary/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["orders_total"], 1)
        self.assertEqual(response.json()["pending_payment_orders"], 1)

    def test_staff_can_confirm_payment_and_mark_delivery(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        self.login_customer()
        order_response = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Ventas",
                "phone": "70000014",
                "items": [{"product_id": product.id, "quantity": 1}],
                "fulfillment_method": "pickup",
            },
            content_type="application/json",
        )
        order = Order.objects.get(id=order_response.json()["id"])
        user_model = get_user_model()
        staff = user_model.objects.create_user("vendedor", "vendedor@test.local", "admin123")
        assign_role(staff, ROLE_SELLER)
        self.client.force_login(staff)

        paid = self.client.post("/ventas/", data={"sale_code": order.sale_code, "action": "mark_paid"})
        delivered = self.client.post("/ventas/", data={"sale_code": order.sale_code, "action": "mark_delivered"})

        order.refresh_from_db()
        order.payment.refresh_from_db()
        self.assertEqual(paid.status_code, 200)
        self.assertEqual(delivered.status_code, 200)
        self.assertEqual(order.payment.status, Payment.STATUS_CONFIRMED)
        self.assertEqual(order.status, Order.STATUS_DELIVERED)

    def test_can_simulate_web_payment_for_ticket_preview(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        self.login_customer()
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        order_response = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Pago Demo",
                "phone": "70000015",
                "items": [{"product_id": product.id, "quantity": 1}],
                "fulfillment_method": "pickup",
            },
            content_type="application/json",
        )
        order = Order.objects.get(id=order_response.json()["id"])

        response = self.client.post(f"/api/orders/{order.id}/simulate-payment/", data={}, content_type="application/json")

        order.refresh_from_db()
        order.payment.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sale_code"], order.sale_code)
        self.assertEqual(response.json()["payment"]["status"], Payment.STATUS_CONFIRMED)
        self.assertEqual(order.payment.status, Payment.STATUS_CONFIRMED)
        self.assertEqual(order.status, Order.STATUS_CONFIRMED)

    def test_receipt_pdf_is_blocked_until_payment_confirmed(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        self.login_customer()
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        order_response = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente PDF",
                "phone": "70000016",
                "items": [{"product_id": product.id, "quantity": 1}],
                "fulfillment_method": "pickup",
            },
            content_type="application/json",
        )
        order_id = order_response.json()["id"]

        blocked = self.client.get(f"/api/orders/{order_id}/receipt.pdf")
        self.client.post(f"/api/orders/{order_id}/simulate-payment/", data={}, content_type="application/json")
        allowed = self.client.get(f"/api/orders/{order_id}/receipt.pdf")

        self.assertEqual(blocked.status_code, 400)
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed["Content-Type"], "application/pdf")

    def test_customer_uploads_qr_proof_and_admin_confirms_payment(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        self.login_customer()
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        order_response = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente QR Manual",
                "phone": "70000018",
                "items": [{"product_id": product.id, "quantity": 1}],
                "fulfillment_method": "pickup",
            },
            content_type="application/json",
        )
        order = Order.objects.get(id=order_response.json()["id"])
        proof = SimpleUploadedFile("comprobante.png", b"fake-png-proof", content_type="image/png")

        submitted = self.client.post(
            f"/api/orders/{order.id}/payment-proof/",
            data={"proof_file": proof, "proof_reference": "TRX-123456"},
        )

        order.payment.refresh_from_db()
        self.assertEqual(submitted.status_code, 200)
        self.assertEqual(order.payment.status, Payment.STATUS_SUBMITTED)
        self.assertEqual(order.payment.proof_reference, "TRX-123456")
        self.assertTrue(order.payment.proof_file.name)

        user_model = get_user_model()
        admin = user_model.objects.create_superuser("admin-payments", "admin-payments@test.local", "admin123")
        self.client.force_login(admin)
        reviewed = self.client.post(
            f"/api/admin/payments/{order.payment.id}/review/",
            data={"action": "confirm", "note": "Validado en Banco Union"},
            content_type="application/json",
        )

        order.refresh_from_db()
        order.payment.refresh_from_db()
        self.assertEqual(reviewed.status_code, 200)
        self.assertEqual(order.payment.status, Payment.STATUS_CONFIRMED)
        self.assertEqual(order.status, Order.STATUS_CONFIRMED)

    def test_mobile_register_login_profile_and_token_order(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()

        registered = self.client.post(
            "/api/auth/register/",
            data={
                "username": "mobile-cliente",
                "password": "cliente123",
                "full_name": "Cliente Mobile",
                "phone": "70000019",
                "email": "mobile@test.local",
            },
            content_type="application/json",
        )
        token = registered.json()["token"]
        self.assertEqual(registered.status_code, 201)
        self.assertEqual(registered.json()["user"]["role"], "Cliente")

        profile = self.client.patch(
            "/api/auth/profile/",
            data={"address": "Direccion mobile"},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Token {token}",
        )
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["user"]["customer"]["address"], "Direccion mobile")

        order_response = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Mobile",
                "phone": "70000019",
                "email": "mobile@test.local",
                "items": [{"product_id": product.id, "quantity": 1}],
                "fulfillment_method": "pickup",
            },
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Token {token}",
        )
        self.assertEqual(order_response.status_code, 201)
        self.assertEqual(Order.objects.get(id=order_response.json()["id"]).customer.user.username, "mobile-cliente")

        login_response = self.client.post(
            "/api/auth/login/",
            data={"username": "mobile-cliente", "password": "cliente123"},
            content_type="application/json",
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertEqual(login_response.json()["token"], token)

    def test_mobile_admin_can_list_pending_qr_payments(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        self.login_customer()
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        order_response = self.client.post(
            "/api/orders/create/",
            data={
                "full_name": "Cliente Pago Mobile",
                "phone": "70000020",
                "items": [{"product_id": product.id, "quantity": 1}],
            },
            content_type="application/json",
        )
        order = Order.objects.get(id=order_response.json()["id"])
        proof = SimpleUploadedFile("comprobante.png", b"fake-png-proof", content_type="image/png")
        self.client.post(f"/api/orders/{order.id}/payment-proof/", data={"proof_file": proof})

        user_model = get_user_model()
        admin = user_model.objects.create_superuser("admin-mobile", "admin-mobile@test.local", "admin123")
        assign_role(admin, ROLE_ADMIN)
        token = Token.objects.create(user=admin)
        response = self.client.get("/api/admin/payments/pending/", HTTP_AUTHORIZATION=f"Token {token.key}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["order"]["sale_code"], order.sale_code)

    def test_seller_local_sale_confirms_payment_and_records_seller(self):
        call_command("import_inventory_excel", str(FIXTURE_PATH))
        user_model = get_user_model()
        seller = user_model.objects.create_user("seller-local", "seller-local@test.local", "admin123")
        assign_role(seller, ROLE_SELLER)
        self.client.force_login(seller)
        product = Product.objects.filter(available_for_sale=True, stock_total__gt=0).first()
        starting_stock = product.stock_total

        response = self.client.post(
            "/api/seller/local-sales/",
            data={
                "full_name": "Cliente Local",
                "phone": "70000017",
                "payment_method": "cash",
                "items": [{"product_id": product.id, "quantity": 1}],
            },
            content_type="application/json",
        )

        order = Order.objects.get(id=response.json()["id"])
        product.refresh_from_db()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(order.seller, seller)
        self.assertEqual(order.payment.status, Payment.STATUS_CONFIRMED)
        self.assertEqual(order.status, Order.STATUS_CONFIRMED)
        self.assertEqual(product.stock_total, starting_stock - 1)

    def test_role_restricted_pages(self):
        user_model = get_user_model()
        customer = self.login_customer("cliente-rol")
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.client.get("/ventas/").status_code, 302)

        seller = user_model.objects.create_user("seller-rol", "seller-rol@test.local", "admin123")
        assign_role(seller, ROLE_SELLER)
        self.client.force_login(seller)
        self.assertEqual(self.client.get("/ventas/").status_code, 200)
        self.assertEqual(self.client.get("/panel/").status_code, 302)

        admin = user_model.objects.create_superuser("admin-rol", "admin-rol@test.local", "admin123")
        self.client.force_login(admin)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/panel/").status_code, 200)

# Create your tests here.
