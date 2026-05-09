package com.tumomito.mobile

import com.google.gson.annotations.SerializedName

const val ROLE_ADMIN = "Administrador"
const val ROLE_SELLER = "Vendedor"
const val ROLE_CUSTOMER = "Cliente"

data class CustomerDto(
    val id: Int? = null,
    @SerializedName("full_name") val fullName: String = "",
    val phone: String = "",
    val email: String = "",
    val document: String = "",
    val address: String = "",
)

data class UserDto(
    val id: Int = 0,
    val username: String = "",
    val email: String = "",
    @SerializedName("first_name") val firstName: String = "",
    @SerializedName("display_name") val displayName: String = "",
    val role: String = "",
    val customer: CustomerDto? = null,
)

data class AuthResponse(
    val token: String = "",
    val user: UserDto = UserDto(),
    val home: String = "",
)

data class LoginRequest(val username: String, val password: String)

data class RegisterRequest(
    val username: String,
    val password: String,
    @SerializedName("full_name") val fullName: String,
    val phone: String,
    val email: String = "",
    val document: String = "",
    val address: String = "",
)

data class ProfileRequest(
    @SerializedName("full_name") val fullName: String? = null,
    val phone: String? = null,
    val email: String? = null,
    val document: String? = null,
    val address: String? = null,
    val password: String? = null,
)

data class LocationDto(
    val reception: Int = 0,
    val warehouse: Int = 0,
    val showroom: Int = 0,
    val separated: Int = 0,
)

data class ProductDto(
    val id: Int = 0,
    val code: String = "",
    val name: String = "",
    @SerializedName("provider_brand") val providerBrand: String = "",
    val category: String = "",
    val subcategory: String = "",
    val barcode: String = "",
    @SerializedName("image_url") val imageUrl: String = "",
    @SerializedName("short_description") val shortDescription: String = "",
    val specs: Map<String, Any?> = emptyMap(),
    val price: String = "0",
    @SerializedName("price_is_estimated") val priceIsEstimated: Boolean = false,
    @SerializedName("stock_total") val stockTotal: Int = 0,
    val active: Boolean = true,
    @SerializedName("available_for_sale") val availableForSale: Boolean = true,
    @SerializedName("source_sheet") val sourceSheet: String = "",
    val locations: LocationDto? = null,
)

data class ProductWriteRequest(
    val code: String,
    val name: String,
    @SerializedName("provider_brand") val providerBrand: String,
    val category: String = "",
    val subcategory: String = "",
    val barcode: String = "",
    @SerializedName("image_url") val imageUrl: String = "",
    @SerializedName("short_description") val shortDescription: String = "",
    val specs: Map<String, String> = emptyMap(),
    val price: String,
    @SerializedName("price_is_estimated") val priceIsEstimated: Boolean = false,
    val active: Boolean = true,
)

data class StockRequest(val quantity: Int, val note: String = "")

data class CartLine(
    val product: ProductDto,
    val quantity: Int = 1,
    val warrantySelected: Boolean = false,
)

data class OrderItemRequest(
    @SerializedName("product_id") val productId: Int,
    val quantity: Int,
    @SerializedName("warranty_selected") val warrantySelected: Boolean = false,
)

data class CreateOrderRequest(
    @SerializedName("full_name") val fullName: String,
    val phone: String,
    val email: String = "",
    val document: String = "",
    val address: String = "",
    val note: String = "",
    @SerializedName("fulfillment_method") val fulfillmentMethod: String = "pickup",
    @SerializedName("delivery_address") val deliveryAddress: String = "",
    @SerializedName("delivery_place_name") val deliveryPlaceName: String = "",
    @SerializedName("delivery_latitude") val deliveryLatitude: String? = null,
    @SerializedName("delivery_longitude") val deliveryLongitude: String? = null,
    @SerializedName("delivery_scheduled_at") val deliveryScheduledAt: String? = null,
    val items: List<OrderItemRequest>,
)

data class LocalSaleRequest(
    @SerializedName("full_name") val fullName: String,
    val phone: String,
    val email: String = "",
    val document: String = "",
    val address: String = "",
    val note: String = "",
    @SerializedName("payment_method") val paymentMethod: String = "cash",
    val items: List<OrderItemRequest>,
)

data class OrderItemDto(
    val id: Int = 0,
    val product: Int = 0,
    @SerializedName("product_code") val productCode: String = "",
    @SerializedName("product_name") val productName: String = "",
    @SerializedName("unit_price") val unitPrice: String = "0",
    @SerializedName("warranty_selected") val warrantySelected: Boolean = false,
    @SerializedName("warranty_unit_price") val warrantyUnitPrice: String = "0",
    @SerializedName("warranty_total") val warrantyTotal: String = "0",
    val quantity: Int = 0,
    @SerializedName("line_total") val lineTotal: String = "0",
)

data class PaymentDto(
    val id: Int = 0,
    val method: String = "",
    val status: String = "",
    val amount: String = "0",
    @SerializedName("qr_reference") val qrReference: String = "",
    @SerializedName("proof_file") val proofFile: String = "",
    @SerializedName("proof_reference") val proofReference: String = "",
    @SerializedName("submitted_at") val submittedAt: String? = null,
    @SerializedName("reviewed_at") val reviewedAt: String? = null,
    @SerializedName("review_note") val reviewNote: String = "",
    @SerializedName("created_at") val createdAt: String = "",
)

data class OrderDto(
    val id: Int = 0,
    val customer: CustomerDto = CustomerDto(),
    val seller: Int? = null,
    @SerializedName("seller_username") val sellerUsername: String = "",
    val status: String = "",
    val channel: String = "",
    @SerializedName("fulfillment_method") val fulfillmentMethod: String = "",
    val subtotal: String = "0",
    @SerializedName("delivery_fee") val deliveryFee: String = "0",
    val total: String = "0",
    @SerializedName("sale_code") val saleCode: String = "",
    @SerializedName("pickup_ticket_note") val pickupTicketNote: String = "",
    @SerializedName("delivery_address") val deliveryAddress: String = "",
    @SerializedName("delivery_place_name") val deliveryPlaceName: String = "",
    @SerializedName("delivery_latitude") val deliveryLatitude: String? = null,
    @SerializedName("delivery_longitude") val deliveryLongitude: String? = null,
    @SerializedName("delivery_distance_km") val deliveryDistanceKm: String? = null,
    @SerializedName("delivery_scheduled_at") val deliveryScheduledAt: String? = null,
    val note: String = "",
    val items: List<OrderItemDto> = emptyList(),
    val payment: PaymentDto? = null,
    @SerializedName("created_at") val createdAt: String = "",
    @SerializedName("updated_at") val updatedAt: String = "",
)

data class DeliverySlotDto(
    val value: String = "",
    val label: String = "",
    val reserved: Boolean = false,
)

data class DeliverySlotsResponse(val slots: List<DeliverySlotDto> = emptyList())

data class DeliveryQuoteRequest(val latitude: String, val longitude: String)

data class DeliveryQuoteResponse(
    @SerializedName("distance_km") val distanceKm: String = "0",
    @SerializedName("delivery_fee") val deliveryFee: String = "0",
)

data class MobileConfigDto(
    @SerializedName("manual_qr_image_url") val manualQrImageUrl: String = "",
    val currency: String = "Bs",
    val delivery: DeliveryConfigDto = DeliveryConfigDto(),
)

data class DeliveryConfigDto(
    @SerializedName("base_fee") val baseFee: String = "0",
    @SerializedName("km_fee") val kmFee: String = "0",
    val slots: List<DeliverySlotDto> = emptyList(),
)

data class InventorySummaryDto(
    @SerializedName("total_products") val totalProducts: Int = 0,
    @SerializedName("active_products") val activeProducts: Int = 0,
    @SerializedName("available_for_sale") val availableForSale: Int = 0,
    @SerializedName("zero_stock_products") val zeroStockProducts: Int = 0,
    @SerializedName("estimated_price_products") val estimatedPriceProducts: Int = 0,
    val providers: Int = 0,
)

data class BusinessSummaryDto(
    @SerializedName("orders_total") val ordersTotal: Int = 0,
    @SerializedName("sales_total") val salesTotal: String = "0",
    @SerializedName("pending_payment_orders") val pendingPaymentOrders: Int = 0,
    @SerializedName("pending_payment_total") val pendingPaymentTotal: String = "0",
    @SerializedName("delivery_pending") val deliveryPending: Int = 0,
    @SerializedName("pickup_pending") val pickupPending: Int = 0,
)

data class SellerDto(
    val id: Int = 0,
    val username: String = "",
    @SerializedName("full_name") val fullName: String = "",
    val email: String = "",
    @SerializedName("is_active") val isActive: Boolean = true,
)

data class SellerCreateRequest(
    val username: String,
    val password: String,
    @SerializedName("full_name") val fullName: String,
    val email: String = "",
)

data class PasswordResetRequest(val password: String)

data class PaymentReviewRequest(val action: String, val note: String = "")

data class PendingPaymentDto(
    val id: Int = 0,
    val method: String = "",
    val status: String = "",
    val amount: String = "0",
    @SerializedName("qr_reference") val qrReference: String = "",
    @SerializedName("proof_file") val proofFile: String = "",
    @SerializedName("proof_reference") val proofReference: String = "",
    @SerializedName("submitted_at") val submittedAt: String? = null,
    @SerializedName("review_note") val reviewNote: String = "",
    val order: OrderDto = OrderDto(),
)

data class NominatimPlace(
    @SerializedName("display_name") val displayName: String = "",
    val lat: String = "",
    val lon: String = "",
)
