from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from rest_framework import serializers

from inventory.models import (
    Customer,
    ImportBatch,
    InventoryLocation,
    InventoryMovement,
    Order,
    OrderItem,
    Payment,
    Product,
)
from inventory.roles import ROLE_CUSTOMER, ROLE_SELLER, assign_role, role_name
from inventory.services.orders import create_order


class InventoryLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = InventoryLocation
        fields = ["reception", "warehouse", "showroom", "separated"]


class ProductSerializer(serializers.ModelSerializer):
    locations = InventoryLocationSerializer(read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "code",
            "name",
            "provider_brand",
            "category",
            "subcategory",
            "barcode",
            "image_url",
            "short_description",
            "specs",
            "price",
            "price_is_estimated",
            "stock_total",
            "active",
            "available_for_sale",
            "source_sheet",
            "locations",
        ]


class ProductWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = [
            "id",
            "code",
            "name",
            "provider_brand",
            "category",
            "subcategory",
            "barcode",
            "image_url",
            "short_description",
            "specs",
            "price",
            "price_is_estimated",
            "active",
        ]

    def create(self, validated_data):
        product = Product.objects.create(
            **validated_data,
            stock_total=0,
            available_for_sale=False,
            source_sheet=validated_data.get("provider_brand", "Manual"),
        )
        InventoryLocation.objects.create(product=product)
        return product

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.available_for_sale = instance.active and instance.stock_total > 0 and instance.price > 0
        instance.save()
        return instance


class StockAdjustmentSerializer(serializers.Serializer):
    quantity = serializers.IntegerField()
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate_quantity(self, value):
        if value == 0:
            raise serializers.ValidationError("La cantidad no puede ser cero.")
        return value


class ImportBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportBatch
        fields = [
            "id",
            "source_file",
            "original_filename",
            "imported_at",
            "total_rows",
            "total_products",
            "created_products",
            "updated_products",
            "zero_stock_products",
            "estimated_price_products",
            "errors",
        ]


class InventoryExcelUploadSerializer(serializers.Serializer):
    file = serializers.FileField()


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "full_name", "phone", "email", "document", "address"]


class AuthUserSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    customer = CustomerSerializer(source="customer_profile", read_only=True)
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "display_name", "role", "customer"]

    def get_role(self, user):
        return role_name(user)

    def get_display_name(self, user):
        customer = getattr(user, "customer_profile", None)
        if customer:
            return customer.full_name
        return user.get_full_name() or user.username


class MobileLoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        request = self.context.get("request")
        user = authenticate(request, username=attrs["username"], password=attrs["password"])
        if not user:
            raise serializers.ValidationError("Usuario o contrasena incorrectos.")
        if not user.is_active:
            raise serializers.ValidationError("Este usuario esta desactivado.")
        attrs["user"] = user
        return attrs


class MobileRegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(min_length=6, max_length=128, write_only=True)
    full_name = serializers.CharField(max_length=160)
    phone = serializers.CharField(max_length=40)
    email = serializers.EmailField(required=False, allow_blank=True)
    document = serializers.CharField(max_length=50, required=False, allow_blank=True)
    address = serializers.CharField(max_length=220, required=False, allow_blank=True)

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Ese usuario ya existe.")
        return value

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data["username"],
            password=validated_data["password"],
            email=validated_data.get("email", ""),
            first_name=validated_data["full_name"],
        )
        assign_role(user, ROLE_CUSTOMER)
        Customer.objects.create(
            user=user,
            full_name=validated_data["full_name"],
            phone=validated_data["phone"],
            email=validated_data.get("email", ""),
            document=validated_data.get("document", ""),
            address=validated_data.get("address", ""),
        )
        return user


class MobileProfileSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=160, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    document = serializers.CharField(max_length=50, required=False, allow_blank=True)
    address = serializers.CharField(max_length=220, required=False, allow_blank=True)
    password = serializers.CharField(min_length=6, max_length=128, required=False, allow_blank=True, write_only=True)

    def update(self, user, validated_data):
        full_name = validated_data.get("full_name", "").strip()
        email = validated_data.get("email", "").strip()
        if full_name:
            user.first_name = full_name
        if "email" in validated_data:
            user.email = email
        password = validated_data.get("password", "")
        if password:
            user.set_password(password)
        user.save()

        customer, _ = Customer.objects.get_or_create(
            user=user,
            defaults={
                "full_name": full_name or user.get_full_name() or user.username,
                "phone": validated_data.get("phone", ""),
                "email": email,
            },
        )
        for field in ["phone", "email", "document", "address"]:
            if field in validated_data:
                setattr(customer, field, validated_data.get(field, ""))
        if full_name:
            customer.full_name = full_name
        customer.save()
        return user


class OrderItemSerializer(serializers.ModelSerializer):
    product_code = serializers.CharField(source="product.code", read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product",
            "product_code",
            "product_name",
            "unit_price",
            "warranty_selected",
            "warranty_unit_price",
            "warranty_total",
            "quantity",
            "line_total",
        ]


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "method",
            "status",
            "amount",
            "qr_reference",
            "proof_file",
            "proof_reference",
            "submitted_at",
            "reviewed_at",
            "review_note",
            "created_at",
        ]


class OrderSerializer(serializers.ModelSerializer):
    customer = CustomerSerializer(read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    payment = PaymentSerializer(read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "customer",
            "seller",
            "seller_username",
            "status",
            "channel",
            "fulfillment_method",
            "subtotal",
            "delivery_fee",
            "total",
            "sale_code",
            "pickup_ticket_note",
            "delivery_address",
            "delivery_place_name",
            "delivery_latitude",
            "delivery_longitude",
            "delivery_distance_km",
            "delivery_scheduled_at",
            "note",
            "items",
            "payment",
            "created_at",
            "updated_at",
        ]


class CreateOrderItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    warranty_selected = serializers.BooleanField(required=False, default=False)


class CoordinateField(serializers.Field):
    def to_internal_value(self, data):
        try:
            value = Decimal(str(data)).quantize(Decimal("0.0000001"), rounding=ROUND_HALF_UP)
        except (InvalidOperation, TypeError, ValueError):
            raise serializers.ValidationError("Selecciona una ubicacion valida.")
        if value < Decimal("-180") or value > Decimal("180"):
            raise serializers.ValidationError("Selecciona una ubicacion valida.")
        return value

    def to_representation(self, value):
        return str(value)


class CreateOrderSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=160)
    phone = serializers.CharField(max_length=40)
    email = serializers.EmailField(required=False, allow_blank=True)
    document = serializers.CharField(max_length=50, required=False, allow_blank=True)
    address = serializers.CharField(max_length=220, required=False, allow_blank=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)
    fulfillment_method = serializers.ChoiceField(
        choices=[Order.FULFILLMENT_PICKUP, Order.FULFILLMENT_DELIVERY],
        default=Order.FULFILLMENT_PICKUP,
    )
    delivery_address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    delivery_place_name = serializers.CharField(max_length=160, required=False, allow_blank=True)
    delivery_latitude = CoordinateField(required=False)
    delivery_longitude = CoordinateField(required=False)
    delivery_scheduled_at = serializers.DateTimeField(required=False)
    items = CreateOrderItemSerializer(many=True)

    def validate_items(self, value):
        product_ids = [item["product_id"] for item in value]
        products_found = Product.objects.filter(id__in=product_ids).count()
        if products_found != len(set(product_ids)):
            raise serializers.ValidationError("Uno o mas productos no existen.")
        return value

    def create(self, validated_data):
        items = validated_data.pop("items")
        note = validated_data.pop("note", "")
        fulfillment_data = {
            "fulfillment_method": validated_data.pop("fulfillment_method", Order.FULFILLMENT_PICKUP),
            "delivery_address": validated_data.pop("delivery_address", ""),
            "delivery_place_name": validated_data.pop("delivery_place_name", ""),
            "delivery_latitude": validated_data.pop("delivery_latitude", None),
            "delivery_longitude": validated_data.pop("delivery_longitude", None),
            "delivery_scheduled_at": validated_data.pop("delivery_scheduled_at", None),
        }
        request = self.context.get("request")
        user = getattr(getattr(request, "_request", request), "user", None) if request else None
        return create_order(
            customer_data=validated_data,
            items_data=items,
            note=note,
            fulfillment_data=fulfillment_data,
            user=user,
        )


class LocalSaleSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=160)
    phone = serializers.CharField(max_length=40)
    email = serializers.EmailField(required=False, allow_blank=True)
    document = serializers.CharField(max_length=50, required=False, allow_blank=True)
    address = serializers.CharField(max_length=220, required=False, allow_blank=True)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)
    payment_method = serializers.ChoiceField(
        choices=[Payment.METHOD_CASH, Payment.METHOD_QR, Payment.METHOD_TRANSFER],
        default=Payment.METHOD_CASH,
    )
    items = CreateOrderItemSerializer(many=True)

    def validate_items(self, value):
        product_ids = [item["product_id"] for item in value]
        products_found = Product.objects.filter(id__in=product_ids).count()
        if products_found != len(set(product_ids)):
            raise serializers.ValidationError("Uno o mas productos no existen.")
        return value

    def create(self, validated_data):
        items = validated_data.pop("items")
        payment_method = validated_data.pop("payment_method", Payment.METHOD_CASH)
        note = validated_data.pop("note", "")
        request = self.context["request"]
        return create_order(
            customer_data=validated_data,
            items_data=items,
            note=note,
            channel=Order.CHANNEL_SELLER,
            fulfillment_data={"fulfillment_method": Order.FULFILLMENT_PICKUP},
            seller=request.user,
            payment_method=payment_method,
            payment_status=Payment.STATUS_CONFIRMED,
        )


class SellerCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(min_length=6, max_length=128)
    full_name = serializers.CharField(max_length=160)
    email = serializers.EmailField(required=False, allow_blank=True)

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Ese usuario ya existe.")
        return value

    def create(self, validated_data):
        full_name = validated_data.pop("full_name")
        user = User.objects.create_user(
            username=validated_data["username"],
            password=validated_data["password"],
            email=validated_data.get("email", ""),
            first_name=full_name,
            is_staff=False,
        )
        assign_role(user, ROLE_SELLER)
        return user
