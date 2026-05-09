from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from inventory.models import (
    Customer,
    InventoryMovement,
    Order,
    OrderItem,
    Payment,
    Product,
)
from inventory.services.delivery import calculate_delivery_fee, calculate_distance_km

WARRANTY_THRESHOLD = Decimal("500.00")
WARRANTY_RATE = Decimal("0.10")


@transaction.atomic
def create_order(
    *,
    customer_data: dict,
    items_data: list[dict],
    note: str = "",
    channel: str = Order.CHANNEL_WEB,
    fulfillment_data: dict | None = None,
    user=None,
    seller=None,
    payment_method: str = Payment.METHOD_QR,
    payment_status: str = Payment.STATUS_PENDING,
) -> Order:
    if not items_data:
        raise serializers.ValidationError({"items": "El pedido debe tener al menos un producto."})
    fulfillment_data = fulfillment_data or {}
    fulfillment_method = fulfillment_data.get("fulfillment_method", Order.FULFILLMENT_PICKUP)

    customer = _resolve_customer(customer_data=customer_data, user=user)

    order = Order.objects.create(
        customer=customer,
        seller=seller,
        status=Order.STATUS_CONFIRMED if payment_status == Payment.STATUS_CONFIRMED else Order.STATUS_PENDING_PAYMENT,
        channel=channel,
        note=note,
        fulfillment_method=fulfillment_method,
        delivery_address=fulfillment_data.get("delivery_address", ""),
        delivery_place_name=fulfillment_data.get("delivery_place_name", ""),
        delivery_latitude=fulfillment_data.get("delivery_latitude"),
        delivery_longitude=fulfillment_data.get("delivery_longitude"),
        delivery_scheduled_at=fulfillment_data.get("delivery_scheduled_at"),
    )
    subtotal = Decimal("0.00")

    if fulfillment_method == Order.FULFILLMENT_DELIVERY:
        _apply_delivery(order)
    else:
        order.pickup_ticket_note = "Presenta este codigo en caja para retirar tu pedido."

    for item in items_data:
        product = Product.objects.select_for_update().get(pk=item["product_id"])
        quantity = int(item["quantity"])
        if quantity < 1:
            raise serializers.ValidationError({"items": "La cantidad debe ser mayor a cero."})
        if not product.available_for_sale or not product.active:
            raise serializers.ValidationError({"items": f"{product.name} no esta disponible para venta."})
        if product.stock_total < quantity:
            raise serializers.ValidationError(
                {"items": f"Stock insuficiente para {product.name}. Disponible: {product.stock_total}."}
            )

        warranty_selected = bool(item.get("warranty_selected")) and product.price > WARRANTY_THRESHOLD
        warranty_unit_price = calculate_warranty_unit_price(product) if warranty_selected else Decimal("0.00")
        warranty_total = warranty_unit_price * quantity
        line_total = (product.price * quantity) + warranty_total
        OrderItem.objects.create(
            order=order,
            product=product,
            product_name=product.name,
            unit_price=product.price,
            warranty_selected=warranty_selected,
            warranty_unit_price=warranty_unit_price,
            warranty_total=warranty_total,
            quantity=quantity,
            line_total=line_total,
        )
        product.stock_total -= quantity
        product.available_for_sale = product.active and product.stock_total > 0 and product.price > 0
        if product.stock_total == 0:
            product.active = False
        product.save(update_fields=["stock_total", "available_for_sale", "active", "updated_at"])
        InventoryMovement.objects.create(
            product=product,
            movement_type=InventoryMovement.MOVEMENT_SALE,
            quantity=-quantity,
            note=f"Venta {'local' if channel == Order.CHANNEL_SELLER else 'web'} pedido #{order.id}",
            user=seller or (user if getattr(user, "is_authenticated", False) else None),
        )
        subtotal += line_total

    order.subtotal = subtotal
    order.total = subtotal + order.delivery_fee
    order.sale_code = f"NV-{order.id:06d}"
    order.save(update_fields=[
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
        "updated_at",
    ])
    Payment.objects.create(
        order=order,
        method=payment_method,
        status=payment_status,
        amount=order.total,
        qr_reference=f"TUMOMITO-{order.id:06d}",
    )
    return order


def calculate_warranty_unit_price(product: Product) -> Decimal:
    if product.price <= WARRANTY_THRESHOLD:
        return Decimal("0.00")
    return (product.price * WARRANTY_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _resolve_customer(*, customer_data: dict, user=None) -> Customer:
    if user and getattr(user, "is_authenticated", False):
        customer, _ = Customer.objects.get_or_create(
            user=user,
            defaults={
                "full_name": customer_data["full_name"],
                "phone": customer_data["phone"],
                "email": customer_data.get("email", user.email or ""),
                "document": customer_data.get("document", ""),
                "address": customer_data.get("address", ""),
            },
        )
    else:
        customer, _ = Customer.objects.get_or_create(
            phone=customer_data["phone"],
            defaults={
                "full_name": customer_data["full_name"],
                "email": customer_data.get("email", ""),
                "document": customer_data.get("document", ""),
                "address": customer_data.get("address", ""),
            },
        )
    customer.full_name = customer_data["full_name"]
    customer.phone = customer_data["phone"]
    customer.email = customer_data.get("email", "")
    customer.document = customer_data.get("document", "")
    customer.address = customer_data.get("address", "")
    customer.save()
    return customer


def _apply_delivery(order: Order) -> None:
    if order.delivery_latitude is None or order.delivery_longitude is None:
        raise serializers.ValidationError({"delivery": "Selecciona la ubicacion de entrega en el mapa."})
    if not order.delivery_scheduled_at:
        raise serializers.ValidationError({"delivery": "Selecciona un horario de entrega."})
    scheduled_at = timezone.localtime(order.delivery_scheduled_at).replace(minute=0, second=0, microsecond=0)
    if scheduled_at <= timezone.localtime() + timezone.timedelta(hours=1):
        raise serializers.ValidationError({"delivery": "El horario debe tener al menos una hora de anticipacion."})
    if scheduled_at > timezone.localtime() + timezone.timedelta(days=7):
        raise serializers.ValidationError({"delivery": "Solo puedes reservar delivery hasta una semana adelante."})
    if Order.objects.filter(
        fulfillment_method=Order.FULFILLMENT_DELIVERY,
        delivery_scheduled_at=scheduled_at,
    ).exclude(pk=order.pk).exists():
        raise serializers.ValidationError({"delivery": "Ese horario ya esta reservado para otro pedido."})

    distance = calculate_distance_km(order.delivery_latitude, order.delivery_longitude)
    order.delivery_distance_km = distance
    order.delivery_fee = calculate_delivery_fee(distance)
    order.delivery_scheduled_at = scheduled_at
