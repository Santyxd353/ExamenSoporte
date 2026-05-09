# TUMOMITO Android

App Android nativa conectada al backend Django del proyecto.

## Compilar

```powershell
cd "C:\Users\ASUS\Desktop\Examen Soporte\mobile\android"
.\gradlew.bat :app:assembleDebug
```

APK generado:

```text
app\build\outputs\apk\debug\app-debug.apk
```

## Servidor API

La app viene con `http://10.0.2.2:8001/` para emulador Android. En la pantalla de login se puede cambiar el servidor.

- Emulador con backend en puerto `8000`: usar `http://10.0.2.2:8000/`.
- Celular fisico: usar `http://IP_DE_TU_PC:8000/` o el puerto que este usando Docker.

## Funciones incluidas

- Login, registro y perfil por token.
- Tienda, carrito, garantia, recojo, delivery con mapa, QR Banco Union y subida de comprobante.
- Pedidos con detalle y descarga de comprobante PDF.
- Venta local, verificacion de nota y stock para vendedor.
- Dashboard, productos/stock, vendedores, ventas, delivery y pagos pendientes para administrador.
