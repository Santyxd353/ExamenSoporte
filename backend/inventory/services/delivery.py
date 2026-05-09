from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from math import asin, cos, radians, sin, sqrt

from django.conf import settings
from django.utils import timezone

from inventory.models import Order


STORE_LATITUDE = Decimal(str(getattr(settings, "STORE_LATITUDE", "-17.7833000")))
STORE_LONGITUDE = Decimal(str(getattr(settings, "STORE_LONGITUDE", "-63.1821000")))
DELIVERY_BASE_FEE = Decimal(str(getattr(settings, "DELIVERY_BASE_FEE", "8.00")))
DELIVERY_KM_FEE = Decimal(str(getattr(settings, "DELIVERY_KM_FEE", "2.50")))


def calculate_distance_km(latitude: Decimal, longitude: Decimal) -> Decimal:
    earth_radius_km = Decimal("6371.00")
    lat1 = radians(float(STORE_LATITUDE))
    lon1 = radians(float(STORE_LONGITUDE))
    lat2 = radians(float(latitude))
    lon2 = radians(float(longitude))
    diff_lat = lat2 - lat1
    diff_lon = lon2 - lon1
    value = sin(diff_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(diff_lon / 2) ** 2
    distance = 2 * float(earth_radius_km) * asin(sqrt(value))
    return Decimal(str(distance)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_delivery_fee(distance_km: Decimal) -> Decimal:
    return (DELIVERY_BASE_FEE + (distance_km * DELIVERY_KM_FEE)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def available_delivery_slots(days: int = 7) -> list[dict]:
    now = timezone.localtime()
    first_day = now.date()
    reserved = set(
        timezone.localtime(value).replace(minute=0, second=0, microsecond=0)
        for value in Order.objects.filter(
            fulfillment_method=Order.FULFILLMENT_DELIVERY,
            delivery_scheduled_at__gte=now,
        ).values_list("delivery_scheduled_at", flat=True)
        if value
    )
    slots = []
    for day_offset in range(days):
        current_date = first_day + timedelta(days=day_offset)
        for hour in range(9, 19):
            slot = timezone.make_aware(datetime.combine(current_date, time(hour=hour)))
            slot = timezone.localtime(slot)
            if slot <= now + timedelta(hours=1):
                continue
            slots.append(
                {
                    "value": slot.isoformat(),
                    "label": slot.strftime("%d/%m/%Y %H:%M"),
                    "reserved": slot in reserved,
                }
            )
    return slots
