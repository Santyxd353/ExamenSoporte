from inventory.roles import ROLE_ADMIN, ROLE_CUSTOMER, ROLE_SELLER, is_admin, is_customer, is_seller, role_name


def role_context(request):
    user = getattr(request, "user", None)
    return {
        "ROLE_ADMIN": ROLE_ADMIN,
        "ROLE_SELLER": ROLE_SELLER,
        "ROLE_CUSTOMER": ROLE_CUSTOMER,
        "user_role": role_name(user),
        "user_is_admin": is_admin(user),
        "user_is_seller": is_seller(user),
        "user_is_customer": is_customer(user),
    }
