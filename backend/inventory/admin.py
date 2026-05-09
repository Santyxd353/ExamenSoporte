from django.contrib import admin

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


class InventoryLocationInline(admin.StackedInline):
    model = InventoryLocation
    can_delete = False
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "provider_brand",
        "category",
        "price",
        "price_is_estimated",
        "stock_total",
        "active",
        "available_for_sale",
    )
    list_filter = ("category", "provider_brand", "active", "available_for_sale", "price_is_estimated")
    search_fields = ("code", "name", "barcode", "provider_brand", "subcategory")
    inlines = [InventoryLocationInline]


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "original_filename",
        "imported_at",
        "total_products",
        "created_products",
        "updated_products",
        "zero_stock_products",
        "estimated_price_products",
    )
    readonly_fields = (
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
    )


@admin.register(InventoryMovement)
class InventoryMovementAdmin(admin.ModelAdmin):
    list_display = ("product", "movement_type", "quantity", "user", "created_at")
    list_filter = ("movement_type",)
    search_fields = ("product__code", "product__name", "user__username")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        "product",
        "product_name",
        "unit_price",
        "warranty_selected",
        "warranty_unit_price",
        "warranty_total",
        "quantity",
        "line_total",
    )
    can_delete = False


class PaymentInline(admin.StackedInline):
    model = Payment
    extra = 0
    can_delete = False


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("full_name", "user", "phone", "email", "document", "created_at")
    search_fields = ("full_name", "phone", "email", "document", "user__username")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "sale_code",
        "customer",
        "seller",
        "status",
        "payment_status",
        "fulfillment_method",
        "delivery_scheduled_at",
        "total",
        "created_at",
    )
    list_filter = ("status", "channel", "fulfillment_method", "seller", "created_at")
    search_fields = ("sale_code", "customer__full_name", "customer__phone", "payment__qr_reference", "seller__username")
    readonly_fields = (
        "sale_code",
        "subtotal",
        "delivery_fee",
        "total",
        "delivery_distance_km",
        "created_at",
        "updated_at",
    )
    inlines = [OrderItemInline, PaymentInline]

    @admin.display(description="Pago")
    def payment_status(self, obj):
        return obj.payment.get_status_display() if hasattr(obj, "payment") else "Sin pago"


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("order", "method", "status", "amount", "qr_reference", "submitted_at", "reviewed_by", "created_at")
    list_filter = ("method", "status")
    readonly_fields = ("created_at", "updated_at", "submitted_at", "reviewed_at", "reviewed_by")

# Register your models here.
