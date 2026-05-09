package com.tumomito.mobile

import okhttp3.Interceptor
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Response
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query
import retrofit2.http.Url
import java.util.concurrent.TimeUnit

interface TumomitoApi {
    @POST("api/auth/login/")
    suspend fun login(@Body body: LoginRequest): AuthResponse

    @POST("api/auth/register/")
    suspend fun register(@Body body: RegisterRequest): AuthResponse

    @GET("api/auth/me/")
    suspend fun me(): UserDto

    @PATCH("api/auth/profile/")
    suspend fun updateProfile(@Body body: ProfileRequest): AuthResponse

    @POST("api/auth/logout/")
    suspend fun logout(): Map<String, String>

    @GET("api/mobile/config/")
    suspend fun mobileConfig(): MobileConfigDto

    @GET("api/products/")
    suspend fun products(@Query("catalog") catalog: Int? = null): List<ProductDto>

    @GET("api/orders/")
    suspend fun orders(
        @Query("search") search: String? = null,
        @Query("status") status: String? = null,
        @Query("payment_status") paymentStatus: String? = null,
        @Query("fulfillment") fulfillment: String? = null,
        @Query("ordering") ordering: String? = "-created_at",
    ): List<OrderDto>

    @POST("api/orders/create/")
    suspend fun createOrder(@Body body: CreateOrderRequest): OrderDto

    @Multipart
    @POST("api/orders/{id}/payment-proof/")
    suspend fun submitProof(
        @Path("id") orderId: Int,
        @Part proofFile: MultipartBody.Part,
        @Part("proof_reference") proofReference: RequestBody,
    ): OrderDto

    @GET("api/delivery/slots/")
    suspend fun deliverySlots(): DeliverySlotsResponse

    @POST("api/delivery/quote/")
    suspend fun deliveryQuote(@Body body: DeliveryQuoteRequest): DeliveryQuoteResponse

    @GET
    suspend fun searchPlaces(@Url url: String): List<NominatimPlace>

    @GET("api/inventory/summary/")
    suspend fun inventorySummary(): InventorySummaryDto

    @GET("api/business/summary/")
    suspend fun businessSummary(): BusinessSummaryDto

    @POST("api/seller/local-sales/")
    suspend fun localSale(@Body body: LocalSaleRequest): OrderDto

    @GET("api/seller/orders/by-code/")
    suspend fun orderByCode(@Query("sale_code") saleCode: String): OrderDto

    @POST("api/seller/orders/{id}/mark-delivered/")
    suspend fun markDelivered(@Path("id") orderId: Int, @Body body: Map<String, String> = emptyMap()): OrderDto

    @GET("api/admin/products/")
    suspend fun adminProducts(): List<ProductDto>

    @POST("api/admin/products/")
    suspend fun createProduct(@Body body: ProductWriteRequest): ProductDto

    @PATCH("api/admin/products/{id}/")
    suspend fun updateProduct(@Path("id") productId: Int, @Body body: Map<String, Any?>): ProductDto

    @POST("api/admin/products/{id}/stock/")
    suspend fun adjustStock(@Path("id") productId: Int, @Body body: StockRequest): ProductDto

    @GET("api/admin/sellers/")
    suspend fun sellers(): List<SellerDto>

    @POST("api/admin/sellers/")
    suspend fun createSeller(@Body body: SellerCreateRequest): SellerDto

    @POST("api/admin/sellers/{id}/reset-password/")
    suspend fun resetSellerPassword(@Path("id") userId: Int, @Body body: PasswordResetRequest): Map<String, String>

    @GET("api/admin/payments/pending/")
    suspend fun pendingPayments(@Query("search") search: String? = null): List<PendingPaymentDto>

    @POST("api/admin/payments/{id}/review/")
    suspend fun reviewPayment(@Path("id") paymentId: Int, @Body body: PaymentReviewRequest): OrderDto
}

object ApiFactory {
    fun create(baseUrl: String, token: String?): TumomitoApi {
        val normalizedBaseUrl = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
        val logging = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BASIC
        }
        val client = OkHttpClient.Builder()
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(45, TimeUnit.SECONDS)
            .addInterceptor(Interceptor { chain ->
                val original = chain.request()
                val builder = original.newBuilder()
                    .header("Accept", "application/json")
                    .header("User-Agent", "TumomitoMobile/1.0")
                if (!token.isNullOrBlank() && !original.url.host.contains("nominatim")) {
                    builder.header("Authorization", "Token $token")
                }
                chain.proceed(builder.build())
            })
            .addInterceptor(logging)
            .build()
        return Retrofit.Builder()
            .baseUrl(normalizedBaseUrl)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(TumomitoApi::class.java)
    }
}
