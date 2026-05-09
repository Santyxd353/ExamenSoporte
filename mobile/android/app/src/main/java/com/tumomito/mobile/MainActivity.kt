package com.tumomito.mobile

import android.annotation.SuppressLint
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Divider
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException
import java.net.URLEncoder
import java.text.NumberFormat
import java.util.Locale

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            TumomitoTheme {
                TumomitoApp()
            }
        }
    }
}

private val Primary = Color(0xFF19281D)
private val Secondary = Color(0xFFDFC8A9)
private val Paper = Color(0xFFFFFCF6)
private val Line = Color(0xFFE1D8C9)
private val Danger = Color(0xFF9B2F24)

@Composable
fun TumomitoTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = lightColorScheme(
            primary = Primary,
            onPrimary = Color.White,
            secondary = Secondary,
            onSecondary = Primary,
            background = Paper,
            surface = Color.White,
            onSurface = Color(0xFF101B14),
        ),
        content = content,
    )
}

data class AppTab(val key: String, val label: String, val short: String)

@Composable
fun TumomitoApp() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val store = remember { SessionStore(context) }
    var baseUrl by remember { mutableStateOf(BuildConfig.DEFAULT_API_BASE_URL) }
    var token by remember { mutableStateOf("") }
    var user by remember { mutableStateOf<UserDto?>(null) }
    var loading by remember { mutableStateOf(true) }
    var message by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        val saved = store.session.first()
        baseUrl = saved.baseUrl
        token = saved.token
        if (saved.token.isNotBlank()) {
            runCatching { ApiFactory.create(saved.baseUrl, saved.token).me() }
                .onSuccess { user = it }
                .onFailure { store.clearToken(); token = "" }
        }
        loading = false
    }

    val api = remember(baseUrl, token) { ApiFactory.create(baseUrl, token.ifBlank { null }) }

    Surface(Modifier.fillMaxSize(), color = Paper) {
        when {
            loading -> CenteredLoading()
            user == null -> AuthScreen(
                baseUrl = baseUrl,
                onBaseUrlChanged = {
                    baseUrl = if (it.endsWith("/")) it else "$it/"
                    scope.launch { store.saveBaseUrl(baseUrl) }
                },
                onLogin = { username, password ->
                    scope.launch {
                        runApi(context) {
                            val response = api.login(LoginRequest(username, password))
                            token = response.token
                            user = response.user
                            store.saveToken(response.token)
                        }
                    }
                },
                onRegister = { request ->
                    scope.launch {
                        runApi(context) {
                            val response = api.register(request)
                            token = response.token
                            user = response.user
                            store.saveToken(response.token)
                        }
                    }
                },
            )
            else -> RoleApp(
                api = api,
                baseUrl = baseUrl,
                token = token,
                user = user!!,
                onUserChanged = { user = it },
                onMessage = { message = it },
                onLogout = {
                    scope.launch {
                        runCatching { api.logout() }
                        store.clearToken()
                        token = ""
                        user = null
                    }
                },
            )
        }
    }

    if (message.isNotBlank()) {
        LaunchedEffect(message) {
            Toast.makeText(context, message, Toast.LENGTH_LONG).show()
            message = ""
        }
    }
}

@Composable
fun RoleApp(
    api: TumomitoApi,
    baseUrl: String,
    token: String,
    user: UserDto,
    onUserChanged: (UserDto) -> Unit,
    onMessage: (String) -> Unit,
    onLogout: () -> Unit,
) {
    val tabs = remember(user.role) { tabsForRole(user.role) }
    var selected by remember(user.role) { mutableStateOf(tabs.first().key) }

    Scaffold(
        topBar = {
            HeaderBar(user = user, onLogout = onLogout)
        },
        bottomBar = {
            NavigationBar(containerColor = Primary, contentColor = Color.White) {
                tabs.forEach { tab ->
                    NavigationBarItem(
                        selected = selected == tab.key,
                        onClick = { selected = tab.key },
                        icon = { Text(tab.short, fontWeight = FontWeight.Black) },
                        label = { Text(tab.label, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                    )
                }
            }
        },
    ) { padding ->
        Box(Modifier.padding(padding)) {
            when (selected) {
                "store" -> StoreScreen(api, baseUrl, token, user, onMessage)
                "orders" -> OrdersScreen(api, baseUrl, token, onMessage)
                "profile" -> ProfileScreen(api, user, onUserChanged, onMessage)
                "seller_sale" -> SellerSaleScreen(api, baseUrl, token, onMessage)
                "seller_verify" -> SellerVerifyScreen(api, baseUrl, token, onMessage)
                "stock" -> StockScreen(api, onMessage)
                "dashboard" -> AdminDashboardScreen(api, onMessage)
                "products" -> AdminProductsScreen(api, onMessage)
                "sellers" -> AdminSellersScreen(api, onMessage)
                "sales" -> AdminSalesScreen(api, baseUrl, token, onMessage)
                "delivery" -> AdminDeliveryScreen(api, baseUrl, onMessage)
                "payments" -> AdminPaymentsScreen(api, onMessage)
            }
        }
    }
}

fun tabsForRole(role: String): List<AppTab> = when (role) {
    ROLE_ADMIN -> listOf(
        AppTab("dashboard", "Dashboard", "D"),
        AppTab("products", "Stock", "S"),
        AppTab("sellers", "Usuarios", "U"),
        AppTab("sales", "Ventas", "V"),
        AppTab("delivery", "Delivery", "E"),
        AppTab("payments", "Pagos", "P"),
        AppTab("profile", "Perfil", "M"),
    )
    ROLE_SELLER -> listOf(
        AppTab("seller_sale", "Venta", "V"),
        AppTab("seller_verify", "Verificar", "N"),
        AppTab("stock", "Stock", "S"),
        AppTab("profile", "Perfil", "M"),
    )
    else -> listOf(
        AppTab("store", "Tienda", "T"),
        AppTab("orders", "Pedidos", "P"),
        AppTab("profile", "Perfil", "M"),
    )
}

@Composable
fun HeaderBar(user: UserDto, onLogout: () -> Unit) {
    Row(
        Modifier
            .fillMaxWidth()
            .background(Primary)
            .padding(16.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Column(Modifier.weight(1f)) {
            Text("TUMOMITO", color = Secondary, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Black)
            Text("${user.displayName.ifBlank { user.username }} | ${user.role}", color = Color.White.copy(alpha = .78f))
        }
        OutlinedButton(
            onClick = onLogout,
            border = BorderStroke(1.dp, Secondary),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = Secondary),
        ) { Text("Salir") }
    }
}

@Composable
fun AuthScreen(
    baseUrl: String,
    onBaseUrlChanged: (String) -> Unit,
    onLogin: (String, String) -> Unit,
    onRegister: (RegisterRequest) -> Unit,
) {
    var register by remember { mutableStateOf(false) }
    var username by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var fullName by remember { mutableStateOf("") }
    var phone by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var server by remember(baseUrl) { mutableStateOf(baseUrl) }

    LazyColumn(Modifier.fillMaxSize().padding(18.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item {
            Text("TUMOMITO Mobile", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Black, color = Primary)
            Text("App Android conectada al sistema web, inventario, ventas y pagos QR.", color = Color.DarkGray)
        }
        item {
            SectionCard {
                Text(if (register) "Crear cuenta cliente" else "Iniciar sesion", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(10.dp))
                Field("Servidor API", server, { server = it; onBaseUrlChanged(it) })
                Field("Usuario", username, { username = it })
                Field("Contrasena", password, { password = it }, password = true)
                AnimatedVisibility(register) {
                    Column {
                        Field("Nombre completo", fullName, { fullName = it })
                        Field("Telefono", phone, { phone = it })
                        Field("Correo", email, { email = it })
                    }
                }
                Button(
                    modifier = Modifier.fillMaxWidth(),
                    colors = ButtonDefaults.buttonColors(containerColor = Primary),
                    onClick = {
                        if (register) {
                            onRegister(RegisterRequest(username, password, fullName, phone, email))
                        } else {
                            onLogin(username, password)
                        }
                    },
                ) { Text(if (register) "Registrarme" else "Entrar") }
                TextButton(onClick = { register = !register }) {
                    Text(if (register) "Ya tengo cuenta" else "Crear cuenta cliente")
                }
            }
        }
    }
}

@Composable
fun StoreScreen(api: TumomitoApi, baseUrl: String, token: String, user: UserDto, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var products by remember { mutableStateOf<List<ProductDto>>(emptyList()) }
    var config by remember { mutableStateOf(MobileConfigDto()) }
    var query by remember { mutableStateOf("") }
    var provider by remember { mutableStateOf("") }
    val cart = remember { mutableStateListOf<CartLine>() }
    var selectedProduct by remember { mutableStateOf<ProductDto?>(null) }
    var showCart by remember { mutableStateOf(false) }
    var orderForPayment by remember { mutableStateOf<OrderDto?>(null) }

    LaunchedEffect(Unit) {
        runApi(context) {
            products = api.products(catalog = 1)
            config = api.mobileConfig()
        }
    }

    val providers = remember(products) { products.map { it.providerBrand }.distinct().sorted() }
    val filtered = products.filter {
        (query.isBlank() || it.name.contains(query, true) || it.code.contains(query, true) || it.providerBrand.contains(query, true)) &&
            (provider.isBlank() || it.providerBrand == provider)
    }

    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            SectionTitle("Tienda")
            Field("Buscar producto, codigo o marca", query, { query = it })
            HorizontalChips(
                options = listOf("" to "Todos") + providers.map { it to it },
                selected = provider,
                onSelected = { provider = it },
            )
            Button(
                modifier = Modifier.fillMaxWidth(),
                colors = ButtonDefaults.buttonColors(containerColor = Primary),
                onClick = { showCart = true },
            ) { Text("Carrito (${cart.sumOf { it.quantity }}) - ${money(cartTotal(cart))}") }
        }
        items(filtered.chunked(2)) { row ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEach { product ->
                    ProductCard(
                        product = product,
                        modifier = Modifier.weight(1f),
                        onOpen = { selectedProduct = product },
                        onAdd = { addToCart(cart, product); onMessage("Producto agregado") },
                    )
                }
                if (row.size == 1) Spacer(Modifier.weight(1f))
            }
        }
    }

    selectedProduct?.let { product ->
        ProductDetailDialog(
            product = product,
            onDismiss = { selectedProduct = null },
            onAdd = { addToCart(cart, product); selectedProduct = null; onMessage("Producto agregado") },
        )
    }

    if (showCart) {
        CheckoutDialog(
            api = api,
            user = user,
            config = config,
            cart = cart,
            onDismiss = { showCart = false },
            onOrderCreated = {
                orderForPayment = it
                showCart = false
                cart.clear()
            },
            onMessage = onMessage,
        )
    }

    orderForPayment?.let { order ->
        PaymentDialog(
            api = api,
            baseUrl = baseUrl,
            token = token,
            config = config,
            order = order,
            onOrderChanged = { orderForPayment = it },
            onDismiss = { orderForPayment = null },
            onMessage = onMessage,
        )
    }
}

@Composable
fun ProductCard(product: ProductDto, modifier: Modifier = Modifier, onOpen: () -> Unit, onAdd: () -> Unit) {
    Card(
        modifier = modifier.clickable(onClick = onOpen),
        shape = RoundedCornerShape(8.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        elevation = CardDefaults.cardElevation(2.dp),
    ) {
        AsyncImage(
            model = product.imageUrl,
            contentDescription = product.name,
            modifier = Modifier.fillMaxWidth().height(130.dp).background(Line),
            contentScale = ContentScale.Crop,
        )
        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(product.providerBrand.uppercase(), color = Primary.copy(alpha = .72f), fontWeight = FontWeight.Black, style = MaterialTheme.typography.labelSmall)
            Text(product.name, maxLines = 2, overflow = TextOverflow.Ellipsis, fontWeight = FontWeight.Black)
            Text(product.code, color = Color.Gray)
            Pill("${product.stockTotal} unidades")
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                Text(money(product.priceValue()), color = Color(0xFF06724F), fontWeight = FontWeight.Black)
                Button(onClick = onAdd, colors = ButtonDefaults.buttonColors(containerColor = Primary)) { Text("Agregar") }
            }
        }
    }
}

@Composable
fun ProductDetailDialog(product: ProductDto, onDismiss: () -> Unit, onAdd: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = { Button(onClick = onAdd, colors = ButtonDefaults.buttonColors(containerColor = Primary)) { Text("Agregar") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cerrar") } },
        title = { Text(product.name, fontWeight = FontWeight.Black) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                AsyncImage(product.imageUrl, contentDescription = product.name, modifier = Modifier.fillMaxWidth().height(220.dp), contentScale = ContentScale.Crop)
                Text(product.shortDescription.ifBlank { "Producto importado con ficha comercial para venta digital." })
                DetailRow("Codigo", product.code)
                DetailRow("Marca", product.providerBrand)
                DetailRow("Categoria", product.category)
                DetailRow("Subcategoria", product.subcategory)
                DetailRow("Precio", money(product.priceValue()))
                DetailRow("Stock", "${product.stockTotal} unidades")
                if (product.priceValue() > 500.0) {
                    DetailRow("Garantia extendida", "${money(product.priceValue() * .10)} adicionales por unidad")
                }
                product.specs.forEach { (key, value) -> DetailRow(key, value?.toString().orEmpty()) }
            }
        },
    )
}

@Composable
fun CheckoutDialog(
    api: TumomitoApi,
    user: UserDto,
    config: MobileConfigDto,
    cart: MutableList<CartLine>,
    onDismiss: () -> Unit,
    onOrderCreated: (OrderDto) -> Unit,
    onMessage: (String) -> Unit,
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val customer = user.customer
    var fullName by remember { mutableStateOf(customer?.fullName ?: user.displayName) }
    var phone by remember { mutableStateOf(customer?.phone ?: "") }
    var email by remember { mutableStateOf(customer?.email ?: user.email) }
    var address by remember { mutableStateOf(customer?.address ?: "") }
    var note by remember { mutableStateOf("") }
    var fulfillment by remember { mutableStateOf("pickup") }
    var placeQuery by remember { mutableStateOf("") }
    var selectedPlace by remember { mutableStateOf<NominatimPlace?>(null) }
    var places by remember { mutableStateOf<List<NominatimPlace>>(emptyList()) }
    var quote by remember { mutableStateOf<DeliveryQuoteResponse?>(null) }
    var slot by remember { mutableStateOf(config.delivery.slots.firstOrNull { !it.reserved }?.value.orEmpty()) }

    fun updateDelivery(lat: String, lon: String, name: String) {
        selectedPlace = NominatimPlace(name, lat, lon)
        scope.launch {
            runApi(context) { quote = api.deliveryQuote(DeliveryQuoteRequest(lat, lon)) }
        }
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = {
            Button(
                colors = ButtonDefaults.buttonColors(containerColor = Primary),
                onClick = {
                    scope.launch {
                        runApi(context) {
                            val place = selectedPlace
                            val order = api.createOrder(
                                CreateOrderRequest(
                                    fullName = fullName,
                                    phone = phone,
                                    email = email,
                                    address = address,
                                    note = note,
                                    fulfillmentMethod = fulfillment,
                                    deliveryAddress = if (fulfillment == "delivery") (place?.displayName ?: address) else "",
                                    deliveryPlaceName = if (fulfillment == "delivery") (place?.displayName ?: "Ubicacion seleccionada") else "",
                                    deliveryLatitude = if (fulfillment == "delivery") place?.lat else null,
                                    deliveryLongitude = if (fulfillment == "delivery") place?.lon else null,
                                    deliveryScheduledAt = if (fulfillment == "delivery") slot else null,
                                    items = cart.map { OrderItemRequest(it.product.id, it.quantity, it.warrantySelected) },
                                )
                            )
                            onOrderCreated(order)
                        }
                    }
                },
            ) { Text("Confirmar pedido") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cerrar") } },
        title = { Text("Checkout", fontWeight = FontWeight.Black) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()).heightIn(max = 620.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                cart.forEachIndexed { index, line ->
                    CartLineEditor(
                        line = line,
                        onQuantity = { cart[index] = line.copy(quantity = it.coerceAtLeast(1)) },
                        onWarranty = { cart[index] = line.copy(warrantySelected = it) },
                        onRemove = { cart.removeAt(index) },
                    )
                }
                Divider()
                DetailRow("Subtotal", money(cartTotal(cart)))
                Field("Nombre", fullName, { fullName = it })
                Field("Telefono", phone, { phone = it })
                Field("Correo", email, { email = it })
                Field("Direccion", address, { address = it })
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = fulfillment == "pickup", onClick = { fulfillment = "pickup" }, label = { Text("Recojo") })
                    FilterChip(selected = fulfillment == "delivery", onClick = { fulfillment = "delivery" }, label = { Text("Delivery") })
                }
                AnimatedVisibility(fulfillment == "delivery") {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(placeQuery, { placeQuery = it }, label = { Text("Buscar lugar") }, modifier = Modifier.weight(1f))
                            Button(
                                colors = ButtonDefaults.buttonColors(containerColor = Primary),
                                onClick = {
                                    scope.launch {
                                        runApi(context) {
                                            val encoded = URLEncoder.encode("$placeQuery Santa Cruz Bolivia", "UTF-8")
                                            places = api.searchPlaces("https://nominatim.openstreetmap.org/search?q=$encoded&format=json&limit=5")
                                        }
                                    }
                                },
                            ) { Text("Buscar") }
                        }
                        places.forEach { place ->
                            OutlinedButton(onClick = { updateDelivery(place.lat, place.lon, place.displayName) }) {
                                Text(place.displayName, maxLines = 2, overflow = TextOverflow.Ellipsis)
                            }
                        }
                        DeliveryMap(
                            place = selectedPlace,
                            onPicked = { lat, lon -> updateDelivery(lat, lon, "Ubicacion seleccionada en el mapa") },
                        )
                        DetailRow("Distancia", "${quote?.distanceKm ?: "0"} km")
                        DetailRow("Costo delivery", money(quote?.deliveryFee?.toDoubleOrNull() ?: 0.0))
                        Field("Horario", slot, { slot = it })
                        config.delivery.slots.filter { !it.reserved }.take(8).forEach {
                            OutlinedButton(onClick = { slot = it.value }) { Text(it.label) }
                        }
                    }
                }
                Field("Nota", note, { note = it })
                DetailRow("Total estimado", money(cartTotal(cart) + if (fulfillment == "delivery") (quote?.deliveryFee?.toDoubleOrNull() ?: 0.0) else 0.0))
            }
        },
    )
}

@Composable
fun CartLineEditor(line: CartLine, onQuantity: (Int) -> Unit, onWarranty: (Boolean) -> Unit, onRemove: () -> Unit) {
    SectionCard {
        Text(line.product.name, fontWeight = FontWeight.Black)
        Text("${money(line.product.priceValue())} x ${line.quantity}")
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = { onQuantity(line.quantity - 1) }) { Text("-") }
            Text(line.quantity.toString(), fontWeight = FontWeight.Black)
            OutlinedButton(onClick = { onQuantity(line.quantity + 1) }) { Text("+") }
            TextButton(onClick = onRemove) { Text("Quitar", color = Danger) }
        }
        if (line.product.priceValue() > 500.0) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(line.warrantySelected, onCheckedChange = onWarranty)
                Text("Garantia extendida (+${money(line.product.priceValue() * .10)} por unidad)")
            }
        }
        DetailRow("Linea", money(lineTotal(line)))
    }
}

@Composable
fun PaymentDialog(
    api: TumomitoApi,
    baseUrl: String,
    token: String,
    config: MobileConfigDto,
    order: OrderDto,
    onOrderChanged: (OrderDto) -> Unit,
    onDismiss: () -> Unit,
    onMessage: (String) -> Unit,
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var proofUri by remember { mutableStateOf<Uri?>(null) }
    var proofReference by remember { mutableStateOf("") }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { proofUri = it }
    val paid = order.payment?.status == "confirmed"
    val submitted = order.payment?.status == "submitted"

    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = {
            if (paid) {
                Button(onClick = { downloadReceipt(context, baseUrl, token, order) }, colors = ButtonDefaults.buttonColors(containerColor = Primary)) {
                    Text("Descargar comprobante")
                }
            } else {
                Button(
                    colors = ButtonDefaults.buttonColors(containerColor = Primary),
                    enabled = proofUri != null && !submitted,
                    onClick = {
                        scope.launch {
                            runApi(context) {
                                val part = context.uriToMultipart("proof_file", proofUri!!)
                                val ref = proofReference.toRequestBody("text/plain".toMediaType())
                                val updated = api.submitProof(order.id, part, ref)
                                onOrderChanged(updated)
                                onMessage("Comprobante enviado. Revision maxima: 24 horas.")
                            }
                        }
                    },
                ) { Text(if (submitted) "En revision" else "Subir comprobante") }
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cerrar") } },
        title = { Text(if (paid) "Pago aprobado" else "Pago QR Banco Union", fontWeight = FontWeight.Black) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                if (!paid && !submitted) {
                    AsyncImage(config.manualQrImageUrl, contentDescription = "QR Banco Union", modifier = Modifier.fillMaxWidth().height(330.dp), contentScale = ContentScale.Fit)
                }
                DetailRow("Pedido", order.saleCode)
                DetailRow("Monto exacto", money(order.totalValue()))
                DetailRow("Referencia", order.payment?.qrReference ?: "TUMOMITO-${order.id.toString().padStart(6, '0')}")
                DetailRow("Estado", paymentLabel(order.payment?.status.orEmpty()))
                if (submitted) {
                    Text("Tu comprobante esta esperando verificacion. Un encargado lo revisara en un maximo de 24 horas.")
                }
                if (!paid && !submitted) {
                    OutlinedButton(onClick = { picker.launch("*/*") }, modifier = Modifier.fillMaxWidth()) {
                        Text(proofUri?.lastPathSegment ?: "Seleccionar comprobante")
                    }
                    Field("Numero de transaccion opcional", proofReference, { proofReference = it })
                }
            }
        },
    )
}

@Composable
fun OrdersScreen(api: TumomitoApi, baseUrl: String, token: String, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    var orders by remember { mutableStateOf<List<OrderDto>>(emptyList()) }
    var search by remember { mutableStateOf("") }
    var selected by remember { mutableStateOf<OrderDto?>(null) }

    LaunchedEffect(search) {
        runApi(context) { orders = api.orders(search = search.ifBlank { null }) }
    }

    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item {
            SectionTitle("Mis pedidos")
            Field("Buscar por codigo, producto o referencia", search, { search = it })
        }
        items(orders) { order -> OrderCard(order) { selected = order } }
    }
    selected?.let { OrderDetailDialog(order = it, baseUrl = baseUrl, token = token, onDismiss = { selected = null }) }
}

@Composable
fun OrderCard(order: OrderDto, onClick: () -> Unit) {
    Card(
        Modifier.fillMaxWidth().clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        shape = RoundedCornerShape(8.dp),
        border = BorderStroke(1.dp, Line),
    ) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(order.saleCode, fontWeight = FontWeight.Black, color = Primary)
                Pill(paymentLabel(order.payment?.status.orEmpty()))
            }
            Text(order.createdAt.take(19).replace("T", " "))
            DetailRow("Entrega", if (order.fulfillmentMethod == "delivery") "Delivery" else "Recojo en local")
            DetailRow("Productos", order.items.sumOf { it.quantity }.toString())
            DetailRow("Total", money(order.totalValue()))
        }
    }
}

@Composable
fun OrderDetailDialog(order: OrderDto, baseUrl: String, token: String, onDismiss: () -> Unit) {
    val context = LocalContext.current
    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = {
            if (order.payment?.status == "confirmed") {
                Button(onClick = { downloadReceipt(context, baseUrl, token, order) }, colors = ButtonDefaults.buttonColors(containerColor = Primary)) {
                    Text("Descargar comprobante")
                }
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cerrar") } },
        title = { Text(order.saleCode, fontWeight = FontWeight.Black) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                DetailRow("Cliente", order.customer.fullName)
                DetailRow("Telefono", order.customer.phone)
                DetailRow("Correo", order.customer.email)
                DetailRow("Pedido", order.status)
                DetailRow("Pago", paymentLabel(order.payment?.status.orEmpty()))
                DetailRow("Referencia QR", order.payment?.qrReference.orEmpty())
                DetailRow("Entrega", if (order.fulfillmentMethod == "delivery") "Delivery" else "Recojo en local")
                if (order.fulfillmentMethod == "delivery") {
                    DetailRow("Direccion", order.deliveryPlaceName.ifBlank { order.deliveryAddress })
                    DetailRow("Horario", order.deliveryScheduledAt.orEmpty())
                    DetailRow("Delivery", money(order.deliveryFee.toDoubleOrNull() ?: 0.0))
                }
                Divider()
                order.items.forEach { item ->
                    Text(item.productName, fontWeight = FontWeight.Bold)
                    Text("${item.quantity} x ${money(item.unitPrice.toDoubleOrNull() ?: 0.0)} = ${money(item.lineTotal.toDoubleOrNull() ?: 0.0)}")
                    if (item.warrantySelected) Text("Incluye garantia: ${money(item.warrantyTotal.toDoubleOrNull() ?: 0.0)}")
                }
                Divider()
                DetailRow("Subtotal", money(order.subtotal.toDoubleOrNull() ?: 0.0))
                DetailRow("Delivery", money(order.deliveryFee.toDoubleOrNull() ?: 0.0))
                DetailRow("Total", money(order.totalValue()))
            }
        },
    )
}

@Composable
fun ProfileScreen(api: TumomitoApi, user: UserDto, onUserChanged: (UserDto) -> Unit, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var fullName by remember(user) { mutableStateOf(user.customer?.fullName ?: user.displayName) }
    var phone by remember(user) { mutableStateOf(user.customer?.phone ?: "") }
    var email by remember(user) { mutableStateOf(user.customer?.email ?: user.email) }
    var document by remember(user) { mutableStateOf(user.customer?.document ?: "") }
    var address by remember(user) { mutableStateOf(user.customer?.address ?: "") }
    var password by remember { mutableStateOf("") }

    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            SectionTitle("Mi perfil")
            SectionCard {
                Field("Nombre", fullName, { fullName = it })
                Field("Telefono", phone, { phone = it })
                Field("Correo", email, { email = it })
                Field("Documento", document, { document = it })
                Field("Direccion", address, { address = it })
                Field("Nueva contrasena", password, { password = it }, password = true)
                Button(
                    modifier = Modifier.fillMaxWidth(),
                    colors = ButtonDefaults.buttonColors(containerColor = Primary),
                    onClick = {
                        scope.launch {
                            runApi(context) {
                                val response = api.updateProfile(ProfileRequest(fullName, phone, email, document, address, password.ifBlank { null }))
                                onUserChanged(response.user)
                                password = ""
                                onMessage("Perfil actualizado")
                            }
                        }
                    },
                ) { Text("Guardar cambios") }
            }
        }
    }
}

@Composable
fun SellerSaleScreen(api: TumomitoApi, baseUrl: String, token: String, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var products by remember { mutableStateOf<List<ProductDto>>(emptyList()) }
    var query by remember { mutableStateOf("") }
    val cart = remember { mutableStateListOf<CartLine>() }
    var fullName by remember { mutableStateOf("Cliente local") }
    var phone by remember { mutableStateOf("00000000") }
    var paymentMethod by remember { mutableStateOf("cash") }
    var lastOrder by remember { mutableStateOf<OrderDto?>(null) }

    LaunchedEffect(Unit) { runApi(context) { products = api.products() } }
    val filtered = products.filter { query.isBlank() || it.name.contains(query, true) || it.code.contains(query, true) }.take(30)

    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item {
            SectionTitle("Venta local")
            Field("Buscar producto", query, { query = it })
            DetailRow("Total", money(cartTotal(cart)))
        }
        items(filtered) { product ->
            ProductMiniRow(product) { addToCart(cart, product) }
        }
        item {
            SectionCard {
                Text("Carrito local", fontWeight = FontWeight.Black)
                cart.forEachIndexed { index, line -> CartLineEditor(line, { cart[index] = line.copy(quantity = it) }, { cart[index] = line.copy(warrantySelected = it) }, { cart.removeAt(index) }) }
                Field("Cliente", fullName, { fullName = it })
                Field("Telefono", phone, { phone = it })
                HorizontalChips(listOf("cash" to "Efectivo", "qr" to "QR", "transfer" to "Transferencia"), paymentMethod, { paymentMethod = it })
                Button(
                    modifier = Modifier.fillMaxWidth(),
                    colors = ButtonDefaults.buttonColors(containerColor = Primary),
                    onClick = {
                        scope.launch {
                            runApi(context) {
                                lastOrder = api.localSale(LocalSaleRequest(fullName, phone, paymentMethod = paymentMethod, items = cart.map { OrderItemRequest(it.product.id, it.quantity, it.warrantySelected) }))
                                cart.clear()
                                onMessage("Venta registrada")
                            }
                        }
                    },
                ) { Text("Registrar venta") }
            }
        }
    }
    lastOrder?.let { OrderDetailDialog(it, baseUrl, token) { lastOrder = null } }
}

@Composable
fun SellerVerifyScreen(api: TumomitoApi, baseUrl: String, token: String, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var code by remember { mutableStateOf("") }
    var order by remember { mutableStateOf<OrderDto?>(null) }
    var showDetail by remember { mutableStateOf(false) }

    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item {
            SectionTitle("Verificar nota")
            Field("Codigo NV-000000", code, { code = it.uppercase() })
            Button(
                modifier = Modifier.fillMaxWidth(),
                colors = ButtonDefaults.buttonColors(containerColor = Primary),
                onClick = { scope.launch { runApi(context) { order = api.orderByCode(code) } } },
            ) { Text("Buscar pedido") }
        }
        order?.let { found ->
            item {
                SectionCard {
                    Text(found.saleCode, fontWeight = FontWeight.Black)
                    DetailRow("Cliente", found.customer.fullName)
                    DetailRow("Pago", paymentLabel(found.payment?.status.orEmpty()))
                    DetailRow("Estado", found.status)
                    OutlinedButton(onClick = { showDetail = true }, modifier = Modifier.fillMaxWidth()) {
                        Text("Ver detalle completo")
                    }
                    Button(
                        modifier = Modifier.fillMaxWidth(),
                        colors = ButtonDefaults.buttonColors(containerColor = Primary),
                        onClick = {
                            scope.launch {
                                runApi(context) {
                                    order = api.markDelivered(found.id)
                                    onMessage("Pedido marcado como entregado")
                                }
                            }
                        },
                    ) { Text("Marcar entregado") }
                }
            }
        }
    }
    if (showDetail) {
        order?.let { OrderDetailDialog(it, baseUrl, token) { showDetail = false } }
    }
}

@Composable
fun StockScreen(api: TumomitoApi, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    var products by remember { mutableStateOf<List<ProductDto>>(emptyList()) }
    var query by remember { mutableStateOf("") }
    LaunchedEffect(Unit) { runApi(context) { products = api.products() } }
    val filtered = products.filter { query.isBlank() || it.name.contains(query, true) || it.code.contains(query, true) || it.providerBrand.contains(query, true) }
    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        item { SectionTitle("Stock"); Field("Buscar stock", query, { query = it }) }
        items(filtered) { product -> ProductStockCard(product) }
    }
}

@Composable
fun AdminDashboardScreen(api: TumomitoApi, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    var inventory by remember { mutableStateOf(InventorySummaryDto()) }
    var business by remember { mutableStateOf(BusinessSummaryDto()) }
    LaunchedEffect(Unit) {
        runApi(context) {
            inventory = api.inventorySummary()
            business = api.businessSummary()
        }
    }
    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item { SectionTitle("Dashboard administrador") }
        item {
            StatGrid(
                listOf(
                    "Ventas" to money(business.salesTotal.toDoubleOrNull() ?: 0.0),
                    "Pedidos" to business.ordersTotal.toString(),
                    "Pagos pend." to business.pendingPaymentOrders.toString(),
                    "Delivery" to business.deliveryPending.toString(),
                    "Productos" to inventory.totalProducts.toString(),
                    "Disponibles" to inventory.availableForSale.toString(),
                )
            )
        }
    }
}

@Composable
fun AdminProductsScreen(api: TumomitoApi, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var products by remember { mutableStateOf<List<ProductDto>>(emptyList()) }
    var query by remember { mutableStateOf("") }
    var editing by remember { mutableStateOf<ProductDto?>(null) }
    var creating by remember { mutableStateOf(false) }

    suspend fun reload() { products = api.adminProducts() }
    LaunchedEffect(Unit) { runApi(context) { reload() } }
    val filtered = products.filter { query.isBlank() || it.name.contains(query, true) || it.code.contains(query, true) || it.providerBrand.contains(query, true) }

    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        item {
            SectionTitle("Productos y stock")
            Field("Buscar producto", query, { query = it })
            Button(onClick = { creating = true }, colors = ButtonDefaults.buttonColors(containerColor = Primary), modifier = Modifier.fillMaxWidth()) { Text("Crear producto") }
        }
        items(filtered) { product ->
            ProductStockCard(product, admin = true, onEdit = { editing = product }, onStock = { qty ->
                scope.launch { runApi(context) { api.adjustStock(product.id, StockRequest(qty, "Ajuste mobile")); reload(); onMessage("Stock actualizado") } }
            })
        }
    }
    if (creating || editing != null) {
        ProductEditDialog(
            product = editing,
            onDismiss = { creating = false; editing = null },
            onSave = { request ->
                scope.launch {
                    runApi(context) {
                        if (editing == null) api.createProduct(request) else api.updateProduct(editing!!.id, productRequestToPatch(request))
                        reload()
                        creating = false
                        editing = null
                        onMessage("Producto guardado")
                    }
                }
            },
        )
    }
}

@Composable
fun AdminSellersScreen(api: TumomitoApi, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var sellers by remember { mutableStateOf<List<SellerDto>>(emptyList()) }
    var username by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var fullName by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    LaunchedEffect(Unit) { runApi(context) { sellers = api.sellers() } }
    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item {
            SectionTitle("Vendedores")
            SectionCard {
                Field("Usuario", username, { username = it })
                Field("Contrasena temporal", password, { password = it })
                Field("Nombre", fullName, { fullName = it })
                Field("Correo", email, { email = it })
                Button(
                    modifier = Modifier.fillMaxWidth(),
                    colors = ButtonDefaults.buttonColors(containerColor = Primary),
                    onClick = {
                        scope.launch {
                            runApi(context) {
                                api.createSeller(SellerCreateRequest(username, password, fullName, email))
                                sellers = api.sellers()
                                username = ""; password = ""; fullName = ""; email = ""
                                onMessage("Vendedor creado")
                            }
                        }
                    },
                ) { Text("Crear vendedor") }
            }
        }
        items(sellers) { seller ->
            SectionCard {
                Text(seller.fullName.ifBlank { seller.username }, fontWeight = FontWeight.Black)
                Text(seller.username)
                OutlinedButton(onClick = {
                    scope.launch { runApi(context) { api.resetSellerPassword(seller.id, PasswordResetRequest("temporal123")); onMessage("Contrasena: temporal123") } }
                }) { Text("Reset temporal123") }
            }
        }
    }
}

@Composable
fun AdminSalesScreen(api: TumomitoApi, baseUrl: String, token: String, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    var orders by remember { mutableStateOf<List<OrderDto>>(emptyList()) }
    var search by remember { mutableStateOf("") }
    var selected by remember { mutableStateOf<OrderDto?>(null) }
    LaunchedEffect(search) { runApi(context) { orders = api.orders(search = search.ifBlank { null }) } }
    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        item { SectionTitle("Ventas"); Field("Buscar venta, cliente o nota", search, { search = it }) }
        items(orders) { order -> OrderCard(order) { selected = order } }
    }
    selected?.let { OrderDetailDialog(it, baseUrl, token) { selected = null } }
}

@Composable
fun AdminDeliveryScreen(api: TumomitoApi, baseUrl: String, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    var orders by remember { mutableStateOf<List<OrderDto>>(emptyList()) }
    LaunchedEffect(Unit) { runApi(context) { orders = api.orders(fulfillment = "delivery", ordering = "delivery_scheduled_at") } }
    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        item {
            SectionTitle("Delivery")
            Text("Pedidos delivery y datos para preparar etiquetas.")
        }
        items(orders) { order ->
            SectionCard {
                Text(order.saleCode, fontWeight = FontWeight.Black)
                DetailRow("Cliente", order.customer.fullName)
                DetailRow("Telefono", order.customer.phone)
                DetailRow("Horario", order.deliveryScheduledAt.orEmpty())
                DetailRow("Direccion", order.deliveryPlaceName.ifBlank { order.deliveryAddress })
                if (!order.deliveryLatitude.isNullOrBlank() && !order.deliveryLongitude.isNullOrBlank()) {
                    OutlinedButton(onClick = {
                        val uri = Uri.parse("https://www.google.com/maps/search/?api=1&query=${order.deliveryLatitude},${order.deliveryLongitude}")
                        context.startActivity(Intent(Intent.ACTION_VIEW, uri))
                    }) { Text("Abrir mapa") }
                }
            }
        }
    }
}

@Composable
fun AdminPaymentsScreen(api: TumomitoApi, onMessage: (String) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var payments by remember { mutableStateOf<List<PendingPaymentDto>>(emptyList()) }
    var search by remember { mutableStateOf("") }
    suspend fun reload() { payments = api.pendingPayments(search.ifBlank { null }) }
    LaunchedEffect(search) { runApi(context) { reload() } }
    LazyColumn(Modifier.fillMaxSize().padding(12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item { SectionTitle("Pagos pendientes"); Field("Buscar pago", search, { search = it }) }
        items(payments) { payment ->
            SectionCard {
                Text(payment.order.saleCode, fontWeight = FontWeight.Black, color = Primary)
                DetailRow("Cliente", payment.order.customer.fullName)
                DetailRow("Monto", money(payment.amount.toDoubleOrNull() ?: 0.0))
                DetailRow("Referencia", payment.proofReference.ifBlank { payment.qrReference })
                if (payment.proofFile.isNotBlank()) {
                    AsyncImage(payment.proofFile, contentDescription = "Comprobante", modifier = Modifier.fillMaxWidth().height(220.dp), contentScale = ContentScale.Fit)
                    OutlinedButton(onClick = { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(payment.proofFile))) }) { Text("Abrir comprobante") }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.buttonColors(containerColor = Primary),
                        onClick = {
                            scope.launch { runApi(context) { api.reviewPayment(payment.id, PaymentReviewRequest("confirm", "Validado desde mobile")); reload(); onMessage("Pago aprobado") } }
                        },
                    ) { Text("Aprobar") }
                    Button(
                        modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.buttonColors(containerColor = Danger),
                        onClick = {
                            scope.launch { runApi(context) { api.reviewPayment(payment.id, PaymentReviewRequest("reject", "Comprobante rechazado desde mobile")); reload(); onMessage("Pago rechazado") } }
                        },
                    ) { Text("Rechazar") }
                }
            }
        }
    }
}

@Composable
fun ProductMiniRow(product: ProductDto, onAdd: () -> Unit) {
    SectionCard {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            AsyncImage(product.imageUrl, contentDescription = product.name, modifier = Modifier.size(72.dp).background(Line), contentScale = ContentScale.Crop)
            Column(Modifier.weight(1f)) {
                Text(product.name, fontWeight = FontWeight.Black, maxLines = 2, overflow = TextOverflow.Ellipsis)
                Text("${product.code} | ${product.stockTotal} u. | ${money(product.priceValue())}")
            }
            Button(onClick = onAdd, colors = ButtonDefaults.buttonColors(containerColor = Primary)) { Text("+") }
        }
    }
}

@Composable
fun ProductStockCard(product: ProductDto, admin: Boolean = false, onEdit: (() -> Unit)? = null, onStock: ((Int) -> Unit)? = null) {
    SectionCard {
        Text(product.name, fontWeight = FontWeight.Black)
        DetailRow("Codigo", product.code)
        DetailRow("Marca", product.providerBrand)
        DetailRow("Stock", product.stockTotal.toString())
        DetailRow("Precio", money(product.priceValue()))
        if (admin) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = { onEdit?.invoke() }) { Text("Editar") }
                OutlinedButton(onClick = { onStock?.invoke(1) }) { Text("+1") }
                OutlinedButton(onClick = { onStock?.invoke(-1) }) { Text("-1") }
            }
        }
    }
}

@Composable
fun ProductEditDialog(product: ProductDto?, onDismiss: () -> Unit, onSave: (ProductWriteRequest) -> Unit) {
    var code by remember(product) { mutableStateOf(product?.code ?: "") }
    var name by remember(product) { mutableStateOf(product?.name ?: "") }
    var brand by remember(product) { mutableStateOf(product?.providerBrand ?: "") }
    var category by remember(product) { mutableStateOf(product?.category ?: "") }
    var price by remember(product) { mutableStateOf(product?.price ?: "") }
    var image by remember(product) { mutableStateOf(product?.imageUrl ?: "") }
    var description by remember(product) { mutableStateOf(product?.shortDescription ?: "") }
    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = {
            Button(onClick = { onSave(ProductWriteRequest(code, name, brand, category = category, price = price, imageUrl = image, shortDescription = description)) }, colors = ButtonDefaults.buttonColors(containerColor = Primary)) {
                Text("Guardar")
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cerrar") } },
        title = { Text(if (product == null) "Crear producto" else "Editar producto") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Field("Codigo", code, { code = it })
                Field("Nombre", name, { name = it })
                Field("Marca", brand, { brand = it })
                Field("Categoria", category, { category = it })
                Field("Precio", price, { price = it })
                Field("Imagen URL", image, { image = it })
                Field("Descripcion", description, { description = it })
            }
        },
    )
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
fun DeliveryMap(place: NominatimPlace?, onPicked: (String, String) -> Unit) {
    val html = remember {
        """
        <!doctype html><html><head>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <style>html,body,#map{height:100%;margin:0}</style>
        </head><body><div id="map"></div>
        <script>
        var map=L.map('map').setView([-17.7833,-63.1821],13);
        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19}).addTo(map);
        var marker=L.marker([-17.7833,-63.1821],{draggable:true}).addTo(map);
        function pick(lat,lng){ marker.setLatLng([lat,lng]); map.setView([lat,lng],15); Android.pick(String(lat), String(lng)); }
        map.on('click', function(e){ pick(e.latlng.lat, e.latlng.lng); });
        marker.on('dragend', function(e){ var p=e.target.getLatLng(); Android.pick(String(p.lat), String(p.lng)); });
        function setMarker(lat,lng){ marker.setLatLng([lat,lng]); map.setView([lat,lng],15); }
        </script></body></html>
        """.trimIndent()
    }
    AndroidView(
        modifier = Modifier.fillMaxWidth().height(260.dp),
        factory = { context ->
            WebView(context).apply {
                webViewClient = WebViewClient()
                settings.javaScriptEnabled = true
                addJavascriptInterface(object {
                    @JavascriptInterface
                    fun pick(lat: String, lng: String) {
                        post { onPicked(lat, lng) }
                    }
                }, "Android")
                loadDataWithBaseURL("https://localhost/", html, "text/html", "UTF-8", null)
            }
        },
        update = { webView ->
            if (place != null) {
                webView.evaluateJavascript("setMarker(${place.lat}, ${place.lon});", null)
            }
        },
    )
}

@Composable
fun SectionTitle(text: String) {
    Text(text, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Black, color = Primary)
}

@Composable
fun SectionCard(content: @Composable ColumnScope.() -> Unit) {
    Card(
        Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        shape = RoundedCornerShape(8.dp),
        border = BorderStroke(1.dp, Line),
    ) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp), content = content)
    }
}

@Composable
fun Field(label: String, value: String, onValue: (String) -> Unit, password: Boolean = false) {
    OutlinedTextField(
        value = value,
        onValueChange = onValue,
        label = { Text(label) },
        modifier = Modifier.fillMaxWidth(),
        singleLine = !label.contains("Nota", true) && !label.contains("Descripcion", true),
    )
}

@Composable
fun DetailRow(label: String, value: String) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Top) {
        Text(label, color = Color.Gray, modifier = Modifier.weight(1f))
        Text(value, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f), maxLines = 3, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
fun Pill(text: String) {
    Text(
        text,
        color = Primary,
        fontWeight = FontWeight.Black,
        style = MaterialTheme.typography.labelMedium,
        modifier = Modifier.background(Secondary.copy(alpha = .58f), RoundedCornerShape(50)).padding(horizontal = 10.dp, vertical = 5.dp),
    )
}

@Composable
fun HorizontalChips(options: List<Pair<String, String>>, selected: String, onSelected: (String) -> Unit) {
    LazyColumn(Modifier.heightIn(max = 150.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        items(options.chunked(2)) { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                row.forEach { (value, label) ->
                    FilterChip(selected = selected == value, onClick = { onSelected(value) }, label = { Text(label, maxLines = 1) })
                }
            }
        }
    }
}

@Composable
fun StatGrid(items: List<Pair<String, String>>) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        items.chunked(2).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEach { (label, value) ->
                    SectionCard {
                        Text(label, color = Color.Gray)
                        Text(value, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Black, color = Primary)
                    }
                }
            }
        }
    }
}

@Composable
fun CenteredLoading() {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        CircularProgressIndicator(color = Primary)
    }
}

suspend fun runApi(context: Context, block: suspend () -> Unit) {
    runCatching { block() }.onFailure {
        Toast.makeText(context, errorMessage(it), Toast.LENGTH_LONG).show()
    }
}

fun errorMessage(error: Throwable): String {
    if (error is HttpException) {
        return "Error ${error.code()}: ${error.response()?.errorBody()?.string()?.take(180) ?: "Solicitud rechazada"}"
    }
    return error.message ?: "No se pudo completar la operacion."
}

fun addToCart(cart: MutableList<CartLine>, product: ProductDto) {
    val index = cart.indexOfFirst { it.product.id == product.id }
    if (index >= 0) {
        cart[index] = cart[index].copy(quantity = cart[index].quantity + 1)
    } else {
        cart.add(CartLine(product))
    }
}

fun ProductDto.priceValue(): Double = price.toDoubleOrNull() ?: 0.0
fun OrderDto.totalValue(): Double = total.toDoubleOrNull() ?: 0.0
fun lineTotal(line: CartLine): Double {
    val warranty = if (line.warrantySelected && line.product.priceValue() > 500.0) line.product.priceValue() * .10 else 0.0
    return (line.product.priceValue() + warranty) * line.quantity
}
fun cartTotal(cart: List<CartLine>): Double = cart.sumOf { lineTotal(it) }

fun money(value: Double): String {
    val formatter = NumberFormat.getNumberInstance(Locale("es", "BO")).apply {
        minimumFractionDigits = 2
        maximumFractionDigits = 2
    }
    return "Bs ${formatter.format(value)}"
}

fun paymentLabel(status: String): String = when (status) {
    "pending" -> "Pendiente"
    "submitted" -> "En revision"
    "confirmed" -> "Confirmado"
    "rejected" -> "Rechazado"
    else -> status.ifBlank { "Sin pago" }
}

fun productRequestToPatch(request: ProductWriteRequest): Map<String, Any?> = mapOf(
    "code" to request.code,
    "name" to request.name,
    "provider_brand" to request.providerBrand,
    "category" to request.category,
    "subcategory" to request.subcategory,
    "barcode" to request.barcode,
    "image_url" to request.imageUrl,
    "short_description" to request.shortDescription,
    "specs" to request.specs,
    "price" to request.price,
    "price_is_estimated" to request.priceIsEstimated,
    "active" to request.active,
)

fun Context.uriToMultipart(name: String, uri: Uri): MultipartBody.Part {
    val mime = contentResolver.getType(uri) ?: "application/octet-stream"
    val filename = contentResolver.query(uri, null, null, null, null)?.use { cursor ->
        val index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
        if (index >= 0 && cursor.moveToFirst()) cursor.getString(index) else null
    } ?: "comprobante"
    val bytes = contentResolver.openInputStream(uri)?.use { it.readBytes() } ?: ByteArray(0)
    val body = bytes.toRequestBody(mime.toMediaTypeOrNull())
    return MultipartBody.Part.createFormData(name, filename, body)
}

fun downloadReceipt(context: Context, baseUrl: String, token: String, order: OrderDto) {
    val url = "${baseUrl.trimEnd('/')}/api/orders/${order.id}/receipt.pdf"
    val request = DownloadManager.Request(Uri.parse(url))
        .setTitle("Comprobante ${order.saleCode}")
        .setDescription("Nota de venta TUMOMITO")
        .addRequestHeader("Authorization", "Token $token")
        .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
        .setDestinationInExternalPublicDir(android.os.Environment.DIRECTORY_DOWNLOADS, "${order.saleCode}.pdf")
    val manager = context.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
    manager.enqueue(request)
    Toast.makeText(context, "Descargando comprobante", Toast.LENGTH_LONG).show()
}
