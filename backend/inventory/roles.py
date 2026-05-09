from django.contrib.auth.models import Group
from django.shortcuts import redirect


ROLE_ADMIN = "Administrador"
ROLE_SELLER = "Vendedor"
ROLE_CUSTOMER = "Cliente"
SYSTEM_ROLES = [ROLE_ADMIN, ROLE_SELLER, ROLE_CUSTOMER]


def ensure_system_groups():
    for role in SYSTEM_ROLES:
        Group.objects.get_or_create(name=role)


def assign_role(user, role):
    ensure_system_groups()
    for group_name in SYSTEM_ROLES:
        user.groups.remove(Group.objects.get(name=group_name))
    user.groups.add(Group.objects.get(name=role))


def is_admin(user):
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user.groups.filter(name=ROLE_ADMIN).exists())
    )


def is_seller(user):
    return bool(user and user.is_authenticated and user.groups.filter(name=ROLE_SELLER).exists())


def is_customer(user):
    if not user or not user.is_authenticated:
        return False
    if is_admin(user) or is_seller(user):
        return False
    return user.groups.filter(name=ROLE_CUSTOMER).exists() or hasattr(user, "customer_profile")


def role_name(user):
    if is_admin(user):
        return ROLE_ADMIN
    if is_seller(user):
        return ROLE_SELLER
    if is_customer(user):
        return ROLE_CUSTOMER
    return ""


def home_for_user(user):
    if is_admin(user):
        return "dashboard"
    if is_seller(user):
        return "sales-page"
    if is_customer(user):
        return "storefront"
    return "login"


def redirect_forbidden_by_role(user):
    return redirect(home_for_user(user))


def can_access_order(user, order):
    if is_admin(user) or is_seller(user):
        return True
    return bool(
        is_customer(user)
        and order.customer.user_id
        and order.customer.user_id == user.id
    )
