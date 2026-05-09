from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Avg, Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from inventory.models import Customer, ImportBatch, InventoryMovement, Order, Payment, Product
from inventory.permissions import IsAdministrator, IsSeller, IsSellerOrAdministrator
from inventory.roles import (
    ROLE_SELLER,
    assign_role,
    can_access_order,
    home_for_user,
    is_admin,
    is_seller,
    redirect_forbidden_by_role,
)
from inventory.serializers import (
    CreateOrderSerializer,
    AuthUserSerializer,
    ImportBatchSerializer,
    InventoryExcelUploadSerializer,
    LocalSaleSerializer,
    MobileLoginSerializer,
    MobileProfileSerializer,
    MobileRegisterSerializer,
    OrderSerializer,
    ProductWriteSerializer,
    ProductSerializer,
    SellerCreateSerializer,
    StockAdjustmentSerializer,
)
from inventory.services.excel_importer import import_inventory_excel
from inventory.services.delivery import (
    DELIVERY_BASE_FEE,
    DELIVERY_KM_FEE,
    STORE_LATITUDE,
    STORE_LONGITUDE,
    available_delivery_slots,
    calculate_delivery_fee,
    calculate_distance_km,
)
from inventory.services.receipts import (
    delivery_maps_url,
    generate_receipt_pdf,
    qr_data_uri,
    receipt_filename,
)


class CsrfExemptSessionAuthentication(SessionAuthentication):
    def enforce_csrf(self, request):
        return


MOBILE_AUTHENTICATION = [TokenAuthentication, CsrfExemptSessionAuthentication]


def _absolute_url(request, value):
    if not value:
        return ""
    if str(value).startswith(("http://", "https://")):
        return str(value)
    return request.build_absolute_uri(value)


def _auth_payload(user):
    token, _ = Token.objects.get_or_create(user=user)
    return {
        "token": token.key,
        "user": AuthUserSerializer(user).data,
        "home": home_for_user(user),
    }


@login_required
def dashboard(request):
    if not is_admin(request.user):
        return redirect_forbidden_by_role(request.user)
    return render(request, "inventory/dashboard.html")


def storefront(request):
    return render(request, "inventory/storefront.html", {"manual_qr_image_url": settings.MANUAL_QR_IMAGE_URL})


@login_required
def orders_page(request):
    return render(request, "inventory/orders.html")


def register_page(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        full_name = request.POST.get("full_name", "").strip()
        phone = request.POST.get("phone", "").strip()
        email = request.POST.get("email", "").strip()
        if not username or not password or not full_name or not phone:
            messages.error(request, "Completa usuario, contrasena, nombre y telefono.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, "Ese usuario ya existe.")
        else:
            user = User.objects.create_user(username=username, password=password, email=email)
            assign_role(user, "Cliente")
            Customer.objects.create(user=user, full_name=full_name, phone=phone, email=email)
            login(request, user)
            return redirect("storefront")
    return render(request, "inventory/register.html")


def login_page(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            next_url = request.GET.get("next")
            return redirect(next_url or home_for_user(user))
        messages.error(request, "Usuario o contrasena incorrectos.")
    return render(request, "inventory/login.html")


def logout_page(request):
    logout(request)
    return redirect("storefront")


@api_view(["POST"])
@permission_classes([AllowAny])
def mobile_login(request):
    serializer = MobileLoginSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    return Response(_auth_payload(serializer.validated_data["user"]))


@api_view(["POST"])
@permission_classes([AllowAny])
@transaction.atomic
def mobile_register(request):
    serializer = MobileRegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    return Response(_auth_payload(user), status=status.HTTP_201_CREATED)


@api_view(["GET"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAuthenticated])
def mobile_me(request):
    return Response(AuthUserSerializer(request.user).data)


@api_view(["GET", "PATCH", "PUT"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAuthenticated])
@transaction.atomic
def mobile_profile(request):
    if request.method == "GET":
        return Response(AuthUserSerializer(request.user).data)
    serializer = MobileProfileSerializer(data=request.data, partial=request.method == "PATCH")
    serializer.is_valid(raise_exception=True)
    user = serializer.update(request.user, serializer.validated_data)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "user": AuthUserSerializer(user).data})


@api_view(["POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAuthenticated])
def mobile_logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response({"detail": "Sesion mobile cerrada."})


@api_view(["GET"])
@permission_classes([AllowAny])
def mobile_config(request):
    return Response(
        {
            "manual_qr_image_url": _absolute_url(request, settings.MANUAL_QR_IMAGE_URL),
            "manual_qr_image_path": settings.MANUAL_QR_IMAGE_URL,
            "currency": "Bs",
            "store": {
                "name": "TUMOMITO - Local principal",
                "latitude": str(STORE_LATITUDE),
                "longitude": str(STORE_LONGITUDE),
            },
            "delivery": {
                "base_fee": str(DELIVERY_BASE_FEE),
                "km_fee": str(DELIVERY_KM_FEE),
                "slots": available_delivery_slots(),
            },
            "payments": {
                "manual_qr_enabled": True,
                "proof_max_mb": 5,
                "review_sla_hours": 24,
            },
        }
    )


@login_required
def profile_page(request):
    customer, _ = Customer.objects.get_or_create(
        user=request.user,
        defaults={
            "full_name": request.user.get_full_name() or request.user.username,
            "phone": "",
            "email": request.user.email,
        },
    )
    if request.method == "POST":
        customer.full_name = request.POST.get("full_name", "").strip()
        customer.phone = request.POST.get("phone", "").strip()
        customer.email = request.POST.get("email", "").strip()
        customer.document = request.POST.get("document", "").strip()
        customer.address = request.POST.get("address", "").strip()
        request.user.email = customer.email
        password = request.POST.get("password", "")
        if password:
            request.user.set_password(password)
        customer.save()
        request.user.save()
        if password:
            login(request, request.user)
        messages.success(request, "Perfil actualizado.")
    orders = customer.orders.select_related("payment").prefetch_related("items__product")
    return render(request, "inventory/profile.html", {"customer": customer, "orders": orders})


@login_required
def sales_page(request):
    if not is_seller(request.user):
        return redirect_forbidden_by_role(request.user)
    order = None
    query = request.POST.get("sale_code", request.GET.get("sale_code", "")).strip().upper()
    if query:
        order = (
            Order.objects.select_related("customer", "payment")
            .prefetch_related("items__product")
            .filter(sale_code=query)
            .first()
        )
        if not order:
            messages.error(request, "No se encontro una nota de venta con ese codigo.")
    if request.method == "POST" and order:
        action = request.POST.get("action")
        if action == "mark_paid":
            order.payment.status = Payment.STATUS_CONFIRMED
            order.payment.save(update_fields=["status", "updated_at"])
            order.status = Order.STATUS_CONFIRMED
            order.save(update_fields=["status", "updated_at"])
            messages.success(request, f"Pago de {order.sale_code} confirmado manualmente.")
        elif action == "mark_preparing":
            order.status = Order.STATUS_PREPARING
            order.save(update_fields=["status", "updated_at"])
            messages.success(request, f"Pedido {order.sale_code} marcado en preparacion.")
        elif action == "mark_delivered":
            order.status = Order.STATUS_DELIVERED
            order.save(update_fields=["status", "updated_at"])
            messages.success(request, f"Pedido {order.sale_code} marcado como entregado.")
        elif action == "cancel":
            order.status = Order.STATUS_CANCELLED
            if hasattr(order, "payment"):
                order.payment.status = Payment.STATUS_REJECTED
                order.payment.save(update_fields=["status", "updated_at"])
            order.save(update_fields=["status", "updated_at"])
            messages.success(request, f"Pedido {order.sale_code} cancelado.")
    recent_orders = (
        Order.objects.select_related("customer", "payment")
        .prefetch_related("items__product")
        .order_by("-created_at")[:12]
    )
    pending_orders = Order.objects.filter(status=Order.STATUS_PENDING_PAYMENT).count()
    today_sales = Order.objects.exclude(status=Order.STATUS_CANCELLED).aggregate(total=Sum("total"))["total"] or 0
    return render(
        request,
        "inventory/sales.html",
        {
            "order": order,
            "query": query,
            "recent_orders": recent_orders,
            "pending_orders": pending_orders,
            "today_sales": today_sales,
        },
    )


@login_required
def stock_page(request):
    if not (is_seller(request.user) or is_admin(request.user)):
        return redirect_forbidden_by_role(request.user)
    return render(request, "inventory/stock.html")


@login_required
def panel_page(request):
    if not is_admin(request.user):
        return redirect_forbidden_by_role(request.user)
    active_orders = Order.objects.exclude(status=Order.STATUS_CANCELLED)
    paid_orders = active_orders.filter(payment__status=Payment.STATUS_CONFIRMED)
    sales_total = paid_orders.aggregate(total=Sum("total"))["total"] or 0
    orders_count = active_orders.count()
    average_ticket = paid_orders.aggregate(avg=Avg("total"))["avg"] or 0
    daily_average = sales_total / 7 if sales_total else 0
    context = {
        "sales_total": sales_total,
        "orders_count": orders_count,
        "average_ticket": average_ticket,
        "projected_week": daily_average * 7,
        "delivery_count": paid_orders.filter(fulfillment_method=Order.FULFILLMENT_DELIVERY).count(),
        "pickup_count": paid_orders.filter(fulfillment_method=Order.FULFILLMENT_PICKUP).count(),
        "sellers": User.objects.filter(groups__name=ROLE_SELLER).order_by("username"),
        "products": Product.objects.select_related("locations").order_by("provider_brand", "name")[:80],
        "recent_orders": active_orders.select_related("customer", "seller", "payment").prefetch_related("items__product")[:50],
        "delivery_orders": active_orders.filter(fulfillment_method=Order.FULFILLMENT_DELIVERY)
        .select_related("customer", "seller", "payment")
        .prefetch_related("items__product")[:50],
        "pending_payments": Payment.objects.filter(method=Payment.METHOD_QR, status=Payment.STATUS_SUBMITTED)
        .select_related("order__customer", "order__seller")
        .prefetch_related("order__items__product")
        .order_by("submitted_at")[:80],
    }
    return render(request, "inventory/panel.html", context)


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = Product.objects.select_related("locations").order_by("provider_brand", "name")
        if self.request.query_params.get("catalog") == "1":
            queryset = queryset.filter(active=True, available_for_sale=True, stock_total__gt=0)
        elif not (is_admin(self.request.user) or is_seller(self.request.user)):
            queryset = queryset.filter(active=True, available_for_sale=True, stock_total__gt=0)
        return queryset


class ImportBatchViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ImportBatch.objects.all()
    serializer_class = ImportBatchSerializer
    permission_classes = [IsAdministrator]


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Order.objects.select_related("customer", "payment", "seller").prefetch_related("items__product")
        if not (is_admin(self.request.user) or is_seller(self.request.user)):
            customer = getattr(self.request.user, "customer_profile", None)
            queryset = queryset.filter(customer=customer) if customer else queryset.none()

        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(sale_code__icontains=search)
                | Q(customer__full_name__icontains=search)
                | Q(customer__phone__icontains=search)
                | Q(payment__qr_reference__icontains=search)
                | Q(items__product_name__icontains=search)
                | Q(items__product__code__icontains=search)
            ).distinct()

        status_filter = self.request.query_params.get("status", "").strip()
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        payment_status = self.request.query_params.get("payment_status", "").strip()
        if payment_status:
            queryset = queryset.filter(payment__status=payment_status)
        fulfillment = self.request.query_params.get("fulfillment", "").strip()
        if fulfillment:
            queryset = queryset.filter(fulfillment_method=fulfillment)
        channel = self.request.query_params.get("channel", "").strip()
        if channel:
            queryset = queryset.filter(channel=channel)
        selected_date = self.request.query_params.get("date", "").strip()
        if selected_date:
            queryset = queryset.filter(created_at__date=selected_date)

        ordering = self.request.query_params.get("ordering", "-created_at")
        allowed_ordering = {
            "created_at",
            "-created_at",
            "total",
            "-total",
            "delivery_scheduled_at",
            "-delivery_scheduled_at",
        }
        if ordering in allowed_ordering:
            queryset = queryset.order_by(ordering)
        return queryset


@api_view(["POST"])
@permission_classes([IsAdministrator])
def import_inventory_excel_view(request):
    serializer = InventoryExcelUploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    upload = serializer.validated_data["file"]
    batch = import_inventory_excel(upload, original_filename=upload.name)
    return Response(ImportBatchSerializer(batch).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([AllowAny])
def inventory_summary(request):
    summary = {
        "total_products": Product.objects.count(),
        "active_products": Product.objects.filter(active=True).count(),
        "available_for_sale": Product.objects.filter(available_for_sale=True).count(),
        "zero_stock_products": Product.objects.filter(stock_total=0).count(),
        "estimated_price_products": Product.objects.filter(price_is_estimated=True).count(),
        "providers": Product.objects.values("provider_brand").distinct().count(),
        "products_by_provider": list(
            Product.objects.values("provider_brand")
            .annotate(total=Count("id"))
            .order_by("provider_brand")
        ),
    }
    return Response(summary)


@api_view(["GET"])
@permission_classes([IsAdministrator])
def business_summary(request):
    orders = Order.objects.select_related("customer", "payment").prefetch_related("items__product")
    active_orders = orders.exclude(status=Order.STATUS_CANCELLED)
    low_stock = Product.objects.filter(active=True, stock_total__gt=0, stock_total__lte=3).order_by("stock_total", "name")[:10]
    delivery_schedule = (
        orders.filter(fulfillment_method=Order.FULFILLMENT_DELIVERY, delivery_scheduled_at__isnull=False)
        .exclude(status__in=[Order.STATUS_CANCELLED, Order.STATUS_DELIVERED])
        .order_by("delivery_scheduled_at")[:10]
    )
    recent_orders = orders.order_by("-created_at")[:8]
    total_sales = active_orders.aggregate(total=Sum("total"))["total"] or 0
    pending_total = active_orders.filter(status=Order.STATUS_PENDING_PAYMENT).aggregate(total=Sum("total"))["total"] or 0
    payload = {
        "orders_total": orders.count(),
        "sales_total": str(total_sales),
        "pending_payment_orders": active_orders.filter(status=Order.STATUS_PENDING_PAYMENT).count(),
        "pending_payment_total": str(pending_total),
        "delivery_pending": delivery_schedule.count(),
        "pickup_pending": active_orders.filter(fulfillment_method=Order.FULFILLMENT_PICKUP).exclude(status=Order.STATUS_DELIVERED).count(),
        "low_stock": [
            {
                "code": product.code,
                "name": product.name,
                "provider_brand": product.provider_brand,
                "stock_total": product.stock_total,
            }
            for product in low_stock
        ],
        "delivery_schedule": [
            {
                "sale_code": order.sale_code,
                "customer": order.customer.full_name,
                "phone": order.customer.phone,
                "scheduled_at": order.delivery_scheduled_at.isoformat() if order.delivery_scheduled_at else "",
                "place": order.delivery_place_name or order.delivery_address,
                "total": str(order.total),
                "status": order.status,
            }
            for order in delivery_schedule
        ],
        "recent_orders": [
            {
                "sale_code": order.sale_code,
                "customer": order.customer.full_name,
                "fulfillment_method": order.fulfillment_method,
                "payment_status": order.payment.status if hasattr(order, "payment") else "",
                "status": order.status,
                "total": str(order.total),
                "created_at": order.created_at.isoformat(),
            }
            for order in recent_orders
        ],
    }
    return Response(payload)


@api_view(["POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAuthenticated])
def create_order_view(request):
    serializer = CreateOrderSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    order = serializer.save()
    return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAuthenticated])
@transaction.atomic
def simulate_order_payment(request, order_id):
    try:
        order = (
            Order.objects.select_for_update()
            .select_related("customer")
            .prefetch_related("items__product")
            .get(pk=order_id)
        )
    except Order.DoesNotExist:
        return Response({"detail": "No se encontro el pedido."}, status=status.HTTP_404_NOT_FOUND)

    if not can_access_order(request.user, order):
        return Response({"detail": "No tienes permiso para confirmar este pedido."}, status=status.HTTP_403_FORBIDDEN)

    if order.status == Order.STATUS_CANCELLED:
        return Response({"detail": "No se puede pagar un pedido cancelado."}, status=status.HTTP_400_BAD_REQUEST)

    if not order.sale_code:
        candidate = f"NV-{order.id:06d}"
        suffix = 1
        while Order.objects.exclude(pk=order.pk).filter(sale_code=candidate).exists():
            candidate = f"NV-{order.id:06d}-{suffix}"
            suffix += 1
        order.sale_code = candidate

    payment, _ = Payment.objects.get_or_create(
        order=order,
        defaults={
            "method": Payment.METHOD_QR,
            "status": Payment.STATUS_PENDING,
            "amount": order.total,
            "qr_reference": f"TUMOMITO-{order.id:06d}",
        },
    )
    payment.status = Payment.STATUS_CONFIRMED
    payment.amount = order.total
    if not payment.qr_reference:
        payment.qr_reference = f"TUMOMITO-{order.id:06d}"
    payment.save(update_fields=["status", "amount", "qr_reference", "updated_at"])

    if order.status == Order.STATUS_PENDING_PAYMENT:
        order.status = Order.STATUS_CONFIRMED
    order.save(update_fields=["status", "sale_code", "updated_at"])
    return Response(OrderSerializer(order).data)


@api_view(["POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAuthenticated])
@transaction.atomic
def submit_order_payment_proof(request, order_id):
    try:
        order = (
            Order.objects.select_for_update()
            .select_related("customer")
            .prefetch_related("items__product")
            .get(pk=order_id)
        )
    except Order.DoesNotExist:
        return Response({"detail": "No se encontro el pedido."}, status=status.HTTP_404_NOT_FOUND)

    if not can_access_order(request.user, order):
        return Response({"detail": "No tienes permiso para subir comprobante de este pedido."}, status=status.HTTP_403_FORBIDDEN)
    if order.status == Order.STATUS_CANCELLED:
        return Response({"detail": "No se puede subir comprobante de un pedido cancelado."}, status=status.HTTP_400_BAD_REQUEST)

    payment, _ = Payment.objects.get_or_create(
        order=order,
        defaults={
            "method": Payment.METHOD_QR,
            "status": Payment.STATUS_PENDING,
            "amount": order.total,
            "qr_reference": f"TUMOMITO-{order.id:06d}",
        },
    )
    if payment.status == Payment.STATUS_CONFIRMED:
        return Response({"detail": "Este pedido ya tiene pago confirmado."}, status=status.HTTP_400_BAD_REQUEST)

    proof_file = request.FILES.get("proof_file")
    proof_reference = request.data.get("proof_reference", "").strip()
    if not proof_file:
        return Response({"detail": "Sube una imagen o PDF del comprobante."}, status=status.HTTP_400_BAD_REQUEST)
    if proof_file.size > 5 * 1024 * 1024:
        return Response({"detail": "El comprobante no debe superar 5 MB."}, status=status.HTTP_400_BAD_REQUEST)
    allowed_types = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
    if proof_file.content_type and proof_file.content_type not in allowed_types:
        return Response({"detail": "El comprobante debe ser imagen JPG, PNG, WEBP o PDF."}, status=status.HTTP_400_BAD_REQUEST)

    payment.proof_file = proof_file
    payment.proof_reference = proof_reference
    payment.status = Payment.STATUS_SUBMITTED
    payment.amount = order.total
    payment.submitted_at = timezone.now()
    payment.reviewed_by = None
    payment.reviewed_at = None
    payment.review_note = ""
    if not payment.qr_reference:
        payment.qr_reference = f"TUMOMITO-{order.id:06d}"
    payment.save(
        update_fields=[
            "proof_file",
            "proof_reference",
            "status",
            "amount",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "review_note",
            "qr_reference",
            "updated_at",
        ]
    )
    order = (
        Order.objects.select_related("customer", "payment", "seller")
        .prefetch_related("items__product")
        .get(pk=order.pk)
    )
    return Response(OrderSerializer(order).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def order_receipt_pdf(request, order_id):
    try:
        order = (
            Order.objects.select_related("customer", "payment", "seller")
            .prefetch_related("items__product")
            .get(pk=order_id)
        )
    except Order.DoesNotExist:
        return Response({"detail": "No se encontro el pedido."}, status=status.HTTP_404_NOT_FOUND)
    if not can_access_order(request.user, order):
        return Response({"detail": "No tienes permiso para descargar este comprobante."}, status=status.HTTP_403_FORBIDDEN)
    if not hasattr(order, "payment") or order.payment.status != Payment.STATUS_CONFIRMED:
        return Response({"detail": "El comprobante PDF solo esta disponible despues de confirmar el pago."}, status=status.HTTP_400_BAD_REQUEST)
    response = HttpResponse(generate_receipt_pdf(order), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{receipt_filename(order)}"'
    return response


@api_view(["POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAdministrator])
@transaction.atomic
def admin_review_payment(request, payment_id):
    try:
        payment = (
            Payment.objects.select_for_update()
            .select_related("order__customer")
            .prefetch_related("order__items__product")
            .get(pk=payment_id)
        )
    except Payment.DoesNotExist:
        return Response({"detail": "No se encontro el pago."}, status=status.HTTP_404_NOT_FOUND)

    action = request.data.get("action", "").strip()
    note = request.data.get("note", "").strip()
    order = payment.order
    if action == "confirm":
        payment.status = Payment.STATUS_CONFIRMED
        payment.review_note = note or "Pago validado manualmente por administrador."
        if order.status == Order.STATUS_PENDING_PAYMENT:
            order.status = Order.STATUS_CONFIRMED
            order.save(update_fields=["status", "updated_at"])
    elif action == "reject":
        payment.status = Payment.STATUS_REJECTED
        payment.review_note = note or "Comprobante rechazado. El cliente debe reenviar el comprobante correcto."
        if order.status != Order.STATUS_CANCELLED:
            order.status = Order.STATUS_PENDING_PAYMENT
            order.save(update_fields=["status", "updated_at"])
    else:
        return Response({"detail": "Accion invalida."}, status=status.HTTP_400_BAD_REQUEST)

    payment.reviewed_by = request.user
    payment.reviewed_at = timezone.now()
    payment.save(update_fields=["status", "review_note", "reviewed_by", "reviewed_at", "updated_at"])
    order = (
        Order.objects.select_related("customer", "payment", "seller")
        .prefetch_related("items__product")
        .get(pk=order.pk)
    )
    return Response(OrderSerializer(order).data)


@api_view(["GET"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAdministrator])
def admin_pending_payments(request):
    payments = (
        Payment.objects.filter(method=Payment.METHOD_QR, status=Payment.STATUS_SUBMITTED)
        .select_related("order__customer", "order__seller", "reviewed_by")
        .prefetch_related("order__items__product")
        .order_by("submitted_at")
    )
    search = request.query_params.get("search", "").strip()
    if search:
        payments = payments.filter(
            Q(order__sale_code__icontains=search)
            | Q(order__customer__full_name__icontains=search)
            | Q(order__customer__phone__icontains=search)
            | Q(qr_reference__icontains=search)
            | Q(proof_reference__icontains=search)
        )
    return Response(
        [
            {
                "id": payment.id,
                "method": payment.method,
                "status": payment.status,
                "amount": str(payment.amount),
                "qr_reference": payment.qr_reference,
                "proof_file": _absolute_url(request, payment.proof_file.url) if payment.proof_file else "",
                "proof_reference": payment.proof_reference,
                "submitted_at": payment.submitted_at.isoformat() if payment.submitted_at else None,
                "review_note": payment.review_note,
                "order": OrderSerializer(payment.order).data,
            }
            for payment in payments
        ]
    )


@api_view(["POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsSeller])
def local_sale_view(request):
    serializer = LocalSaleSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    order = serializer.save()
    return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsSellerOrAdministrator])
def seller_order_by_code(request):
    sale_code = request.query_params.get("sale_code", "").strip().upper()
    if not sale_code:
        return Response({"detail": "Ingresa un codigo de nota de venta."}, status=status.HTTP_400_BAD_REQUEST)
    order = (
        Order.objects.select_related("customer", "payment", "seller")
        .prefetch_related("items__product")
        .filter(sale_code=sale_code)
        .first()
    )
    if not order:
        return Response({"detail": "No se encontro una nota de venta con ese codigo."}, status=status.HTTP_404_NOT_FOUND)
    return Response(OrderSerializer(order).data)


@api_view(["POST"])
@authentication_classes([CsrfExemptSessionAuthentication])
@permission_classes([IsSellerOrAdministrator])
def seller_mark_order_delivered(request, order_id):
    try:
        order = Order.objects.select_related("payment").get(pk=order_id)
    except Order.DoesNotExist:
        return Response({"detail": "No se encontro el pedido."}, status=status.HTTP_404_NOT_FOUND)
    if not hasattr(order, "payment") or order.payment.status != Payment.STATUS_CONFIRMED:
        return Response({"detail": "Solo se puede entregar un pedido pagado."}, status=status.HTTP_400_BAD_REQUEST)
    order.status = Order.STATUS_DELIVERED
    order.save(update_fields=["status", "updated_at"])
    return Response(OrderSerializer(order).data)


@api_view(["GET", "POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAdministrator])
def admin_products(request):
    if request.method == "GET":
        products = Product.objects.select_related("locations").order_by("provider_brand", "name")
        return Response(ProductSerializer(products, many=True).data)
    serializer = ProductWriteSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    product = serializer.save()
    return Response(ProductSerializer(product).data, status=status.HTTP_201_CREATED)


@api_view(["PATCH"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAdministrator])
def admin_product_detail(request, product_id):
    try:
        product = Product.objects.get(pk=product_id)
    except Product.DoesNotExist:
        return Response({"detail": "No se encontro el producto."}, status=status.HTTP_404_NOT_FOUND)
    serializer = ProductWriteSerializer(product, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    product = serializer.save()
    return Response(ProductSerializer(product).data)


@api_view(["POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAdministrator])
@transaction.atomic
def admin_product_stock(request, product_id):
    try:
        product = Product.objects.select_for_update().get(pk=product_id)
    except Product.DoesNotExist:
        return Response({"detail": "No se encontro el producto."}, status=status.HTTP_404_NOT_FOUND)
    serializer = StockAdjustmentSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    quantity = serializer.validated_data["quantity"]
    product.stock_total += quantity
    if product.stock_total < 0:
        return Response({"detail": "El stock no puede quedar negativo."}, status=status.HTTP_400_BAD_REQUEST)
    product.available_for_sale = product.active and product.stock_total > 0 and product.price > 0
    product.save(update_fields=["stock_total", "available_for_sale", "updated_at"])
    InventoryMovement.objects.create(
        product=product,
        movement_type=InventoryMovement.MOVEMENT_RESTOCK if quantity > 0 else InventoryMovement.MOVEMENT_ADJUSTMENT,
        quantity=quantity,
        note=serializer.validated_data.get("note", "Ajuste administrativo"),
        user=request.user,
    )
    return Response(ProductSerializer(product).data)


@api_view(["GET", "POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAdministrator])
def admin_sellers(request):
    if request.method == "GET":
        sellers = User.objects.filter(groups__name=ROLE_SELLER).order_by("username")
        return Response([
            {"id": user.id, "username": user.username, "full_name": user.first_name, "email": user.email, "is_active": user.is_active}
            for user in sellers
        ])
    serializer = SellerCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    return Response(
        {"id": user.id, "username": user.username, "full_name": user.first_name, "email": user.email},
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@authentication_classes(MOBILE_AUTHENTICATION)
@permission_classes([IsAdministrator])
def admin_seller_reset_password(request, user_id):
    try:
        user = User.objects.get(pk=user_id, groups__name=ROLE_SELLER)
    except User.DoesNotExist:
        return Response({"detail": "No se encontro el vendedor."}, status=status.HTTP_404_NOT_FOUND)
    password = request.data.get("password", "").strip()
    if len(password) < 6:
        return Response({"detail": "La contrasena debe tener al menos 6 caracteres."}, status=status.HTTP_400_BAD_REQUEST)
    user.set_password(password)
    user.save(update_fields=["password"])
    return Response({"detail": "Contrasena actualizada."})


@api_view(["GET"])
@permission_classes([IsAdministrator])
def admin_delivery_labels(request):
    selected_date = request.query_params.get("date")
    orders = (
        Order.objects.select_related("customer", "payment")
        .filter(
            fulfillment_method=Order.FULFILLMENT_DELIVERY,
            payment__status=Payment.STATUS_CONFIRMED,
        )
        .exclude(status=Order.STATUS_CANCELLED)
        .order_by("delivery_scheduled_at", "sale_code")
    )
    if selected_date:
        orders = orders.filter(delivery_scheduled_at__date=selected_date)
    labels = []
    for order in orders:
        maps_url = delivery_maps_url(order)
        labels.append({"order": order, "maps_url": maps_url, "qr": qr_data_uri(maps_url)})
    html = render(request, "inventory/delivery_labels.html", {"labels": labels, "selected_date": selected_date})
    return html


@api_view(["GET"])
@permission_classes([AllowAny])
def delivery_config(request):
    return Response(
        {
            "store_latitude": str(STORE_LATITUDE),
            "store_longitude": str(STORE_LONGITUDE),
            "store_name": "TUMOMITO - Local principal",
        }
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def delivery_slots(request):
    return Response({"slots": available_delivery_slots()})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def delivery_quote(request):
    try:
        latitude = Decimal(str(request.data.get("latitude")))
        longitude = Decimal(str(request.data.get("longitude")))
    except (InvalidOperation, TypeError):
        return Response({"detail": "Selecciona una ubicacion valida."}, status=status.HTTP_400_BAD_REQUEST)
    distance = calculate_distance_km(latitude, longitude)
    fee = calculate_delivery_fee(distance)
    return Response({"distance_km": str(distance), "delivery_fee": str(fee)})

# Create your views here.
