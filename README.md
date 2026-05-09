# TUMOMITO - Backend de Inventario

Sistema base para cargar el inventario inicial de TUMOMITO desde Excel.

## Uso Local En Windows

```powershell
cd "C:\Users\ASUS\Desktop\Examen Soporte\backend"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py import_inventory_excel "C:\Users\ASUS\Downloads\Inventario CONFIA a 24 de Agosto.xlsx"
.\.venv\Scripts\python.exe manage.py runserver
```

Endpoints principales:

- `GET /`
- `GET /tienda/`
- `GET /pedidos/`
- `GET /ventas/`
- `GET /cuenta/registro/`
- `GET /cuenta/login/`
- `GET /cuenta/perfil/`
- `GET /api/products/`
- `GET /api/products/?catalog=1`
- `GET /api/inventory/summary/`
- `POST /api/orders/create/`
- `GET /api/delivery/slots/`
- `POST /api/delivery/quote/`
- `GET /api/business/summary/`
- `POST /api/admin/imports/inventory-excel/`

Panel administrativo:

- URL: `http://127.0.0.1:8000/admin/`
- Usuario local: `admin`
- Clave local: `admin123`

Delivery demo:

- Local base: latitud `-17.7833000`, longitud `-63.1821000`.
- Tarifa: Bs 8 base + Bs 2.50 por km.
- Horarios: de 09:00 a 18:00, maximo una semana, un pedido por horario.

Estado actual de pagos:

- El sistema genera referencia QR simulada y registra el pago como pendiente.
- El vendedor puede confirmar manualmente el pago desde `/ventas/`.
- La integracion real de QR/pasarela queda pendiente hasta contar con credenciales y datos del proveedor.

## Docker

Docker Desktop debe estar abierto.

```powershell
cd "C:\Users\ASUS\Desktop\Examen Soporte"
docker compose up --build
```

Luego se puede importar el Excel dentro del contenedor:

```powershell
docker compose exec backend python manage.py import_inventory_excel "/data/downloads/Inventario CONFIA a 24 de Agosto.xlsx"
```
