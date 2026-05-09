from django.conf import settings
from django.db import models


class ImportBatch(models.Model):
    source_file = models.CharField(max_length=260)
    original_filename = models.CharField(max_length=260, blank=True)
    imported_at = models.DateTimeField(auto_now_add=True)
    total_rows = models.PositiveIntegerField(default=0)
    total_products = models.PositiveIntegerField(default=0)
    created_products = models.PositiveIntegerField(default=0)
    updated_products = models.PositiveIntegerField(default=0)
    zero_stock_products = models.PositiveIntegerField(default=0)
    estimated_price_products = models.PositiveIntegerField(default=0)
    errors = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-imported_at"]

    def __str__(self):
        return f"{self.original_filename or self.source_file} ({self.total_products})"


class Product(models.Model):
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=255)
    provider_brand = models.CharField(max_length=120)
    category = models.CharField(max_length=120, blank=True)
    subcategory = models.CharField(max_length=120, blank=True)
    barcode = models.CharField(max_length=80, blank=True)
    image_url = models.URLField(max_length=700, blank=True)
    short_description = models.CharField(max_length=500, blank=True)
    specs = models.JSONField(default=dict, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    price_is_estimated = models.BooleanField(default=False)
    stock_total = models.IntegerField(default=0)
    active = models.BooleanField(default=True)
    available_for_sale = models.BooleanField(default=True)
    source_sheet = models.CharField(max_length=120)
    raw_payload = models.JSONField(default=dict, blank=True)
    import_batch = models.ForeignKey(
        ImportBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["provider_brand", "name"]
        indexes = [
            models.Index(fields=["provider_brand"]),
            models.Index(fields=["active", "available_for_sale"]),
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class InventoryLocation(models.Model):
    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        related_name="locations",
    )
    reception = models.IntegerField(default=0)
    warehouse = models.IntegerField(default=0)
    showroom = models.IntegerField(default=0)
    separated = models.IntegerField(default=0)

    def __str__(self):
        return f"Stock {self.product.code}"


class InventoryMovement(models.Model):
    MOVEMENT_INITIAL_LOAD = "initial_load"
    MOVEMENT_SALE = "sale"
    MOVEMENT_ADJUSTMENT = "adjustment"
    MOVEMENT_RESTOCK = "restock"

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="movements",
    )
    import_batch = models.ForeignKey(
        ImportBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movements",
    )
    movement_type = models.CharField(max_length=40, default=MOVEMENT_INITIAL_LOAD)
    quantity = models.IntegerField()
    note = models.CharField(max_length=255, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inventory_movements",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "product_id"]

    def __str__(self):
        return f"{self.product.code} {self.quantity}"


class Customer(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="customer_profile",
    )
    full_name = models.CharField(max_length=160)
    phone = models.CharField(max_length=40)
    email = models.EmailField(blank=True)
    document = models.CharField(max_length=50, blank=True)
    address = models.CharField(max_length=220, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name


class Order(models.Model):
    STATUS_PENDING_PAYMENT = "pending_payment"
    STATUS_CONFIRMED = "confirmed"
    STATUS_PREPARING = "preparing"
    STATUS_DELIVERED = "delivered"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PENDING_PAYMENT, "Pendiente de pago"),
        (STATUS_CONFIRMED, "Confirmado"),
        (STATUS_PREPARING, "En preparacion"),
        (STATUS_DELIVERED, "Entregado"),
        (STATUS_CANCELLED, "Cancelado"),
    ]

    CHANNEL_WEB = "web"
    CHANNEL_SELLER = "seller"
    CHANNEL_CHOICES = [
        (CHANNEL_WEB, "Web"),
        (CHANNEL_SELLER, "Vendedor"),
    ]

    FULFILLMENT_PICKUP = "pickup"
    FULFILLMENT_DELIVERY = "delivery"
    FULFILLMENT_CHOICES = [
        (FULFILLMENT_PICKUP, "Recojo en local"),
        (FULFILLMENT_DELIVERY, "Delivery"),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="orders")
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="seller_orders",
    )
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=STATUS_PENDING_PAYMENT)
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default=CHANNEL_WEB)
    fulfillment_method = models.CharField(max_length=20, choices=FULFILLMENT_CHOICES, default=FULFILLMENT_PICKUP)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sale_code = models.CharField(max_length=30, unique=True, null=True, blank=True)
    pickup_ticket_note = models.CharField(max_length=255, blank=True)
    delivery_address = models.CharField(max_length=255, blank=True)
    delivery_place_name = models.CharField(max_length=160, blank=True)
    delivery_latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    delivery_longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    delivery_distance_km = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    delivery_scheduled_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["sale_code"]),
            models.Index(fields=["fulfillment_method", "delivery_scheduled_at"]),
        ]

    def __str__(self):
        return f"Pedido #{self.id} - {self.customer.full_name}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="order_items")
    product_name = models.CharField(max_length=255)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    warranty_selected = models.BooleanField(default=False)
    warranty_unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    warranty_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"


class Payment(models.Model):
    METHOD_QR = "qr"
    METHOD_CASH = "cash"
    METHOD_TRANSFER = "transfer"
    METHOD_CHOICES = [
        (METHOD_QR, "QR"),
        (METHOD_CASH, "Efectivo"),
        (METHOD_TRANSFER, "Transferencia"),
    ]

    STATUS_PENDING = "pending"
    STATUS_SUBMITTED = "submitted"
    STATUS_CONFIRMED = "confirmed"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pendiente"),
        (STATUS_SUBMITTED, "En revision"),
        (STATUS_CONFIRMED, "Confirmado"),
        (STATUS_REJECTED, "Rechazado"),
    ]

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name="payment")
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default=METHOD_QR)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    qr_reference = models.CharField(max_length=120, blank=True)
    proof_file = models.FileField(upload_to="payment_proofs/", blank=True)
    proof_reference = models.CharField(max_length=140, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_payments",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_method_display()} {self.amount}"
