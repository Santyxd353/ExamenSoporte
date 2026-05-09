from rest_framework.permissions import BasePermission

from inventory.roles import is_admin, is_customer, is_seller


class IsAdministrator(BasePermission):
    def has_permission(self, request, view):
        return is_admin(request.user)


class IsSellerOrAdministrator(BasePermission):
    def has_permission(self, request, view):
        return is_seller(request.user) or is_admin(request.user)


class IsSeller(BasePermission):
    def has_permission(self, request, view):
        return is_seller(request.user)


class IsCustomer(BasePermission):
    def has_permission(self, request, view):
        return is_customer(request.user)
