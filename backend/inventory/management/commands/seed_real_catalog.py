from __future__ import annotations

from decimal import Decimal
from urllib.parse import quote_plus

from django.core.management.base import BaseCommand
from django.db import transaction

from inventory.models import (
    ImportBatch,
    InventoryLocation,
    InventoryMovement,
    Order,
    OrderItem,
    Payment,
    Product,
)


def image_url(name: str) -> str:
    query = quote_plus(f"{name} official product photo")
    return f"https://tse.mm.bing.net/th?q={query}&w=900&h=650&c=7&rs=1&p=0&o=5&pid=1.7"


def item(
    code: str,
    name: str,
    brand: str,
    category: str,
    subcategory: str,
    price: str,
    stock: int,
    description: str,
    specs: dict[str, str],
) -> dict:
    base_specs = {
        "Marca": brand,
        "Modelo": name,
        "Categoria": category,
        "Subcategoria": subcategory,
        "Color": specs.get("Color", "Segun disponibilidad"),
        "Garantia": specs.get("Garantia", "12 meses por falla de fabrica"),
    }
    base_specs.update(specs)
    return {
        "code": code,
        "name": name,
        "provider_brand": brand,
        "category": category,
        "subcategory": subcategory,
        "price": Decimal(price),
        "stock_total": stock,
        "image_url": image_url(name),
        "short_description": description,
        "specs": base_specs,
    }


def appliance(code, name, brand, subcategory, price, stock, capacity, color, dimensions, weight, power):
    return item(
        code,
        name,
        brand,
        "Electrodomesticos",
        subcategory,
        price,
        stock,
        f"{subcategory} {brand} para uso domestico, seleccionado para un catalogo moderno de tienda.",
        {
            "Capacidad": capacity,
            "Color": color,
            "Medidas": dimensions,
            "Peso": weight,
            "Consumo": power,
            "Uso recomendado": "Hogar, oficina o departamento",
        },
    )


def tv(code, name, brand, price, stock, size, technology, resolution, refresh, ports):
    return item(
        code,
        name,
        brand,
        "Televisores",
        "Smart TV",
        price,
        stock,
        f"Smart TV {brand} {size} con imagen de alta definicion para cine, deportes y gaming.",
        {
            "Tamano": size,
            "Tecnologia": technology,
            "Resolucion": resolution,
            "Frecuencia": refresh,
            "Conectividad": ports,
            "Sistema": "Smart TV con apps de streaming",
            "Color": "Negro",
        },
    )


def console(code, name, brand, price, stock, storage, output, controls, connectivity, dimensions):
    return item(
        code,
        name,
        brand,
        "Consolas",
        "Videojuegos",
        price,
        stock,
        f"Consola {brand} para juegos actuales, entretenimiento y uso familiar.",
        {
            "Almacenamiento": storage,
            "Salida de video": output,
            "Controles incluidos": controls,
            "Conectividad": connectivity,
            "Medidas": dimensions,
            "Uso recomendado": "Gaming, multimedia y juegos familiares",
        },
    )


def electronic(code, name, brand, subcategory, price, stock, screen_or_type, storage, color, connectivity, dimensions):
    return item(
        code,
        name,
        brand,
        "Electronicos varios",
        subcategory,
        price,
        stock,
        f"{subcategory} {brand} real para complementar el catalogo de tecnologia de TUMOMITO.",
        {
            "Tipo": screen_or_type,
            "Memoria/Capacidad": storage,
            "Color": color,
            "Conectividad": connectivity,
            "Medidas": dimensions,
            "Uso recomendado": "Trabajo, estudio, entretenimiento o movilidad",
        },
    )


PRODUCTS = [
    appliance("APPL-001", "LG InstaView Door-in-Door LMXS28596S 28 cu.ft", "LG", "Refrigerador", "25523.10", 8, "28 cu.ft", "Acero inoxidable", "91 x 178 x 91 cm", "150 kg", "Energy Star"),
    appliance("APPL-002", "Samsung Bespoke 4-Door Flex RF29BB8600QL", "Samsung", "Refrigerador", "23943.00", 7, "29 cu.ft", "Acero negro", "91 x 182 x 88 cm", "148 kg", "Inverter digital"),
    appliance("APPL-003", "Whirlpool WRF535SWHZ French Door Refrigerator", "Whirlpool", "Refrigerador", "13793.10", 9, "25 cu.ft", "Acero inoxidable", "90 x 178 x 88 cm", "140 kg", "Eficiencia estandar"),
    appliance("APPL-004", "Mabe RMB300IXMRX0 Bottom Freezer", "Mabe", "Refrigerador", "6210.00", 11, "300 L", "Acero inoxidable", "60 x 170 x 65 cm", "63 kg", "Inverter"),
    appliance("APPL-005", "Bosch Serie 6 SMS6ZCI49E Dishwasher", "Bosch", "Lavavajillas", "9188.70", 6, "14 servicios", "Acero inoxidable", "60 x 84 x 60 cm", "54 kg", "Clase C"),
    appliance("APPL-006", "LG WashTower WKEX200HBA", "LG", "Centro de lavado", "17940.00", 5, "4.5 cu.ft lavado / 7.4 cu.ft secado", "Negro acero", "69 x 188 x 78 cm", "146 kg", "Inverter"),
    appliance("APPL-007", "Samsung Bespoke AI Laundry Combo WD53DBA900HZ", "Samsung", "Lavasecadora", "20700.00", 6, "5.3 cu.ft", "Dark steel", "69 x 111 x 86 cm", "109 kg", "AI Energy"),
    appliance("APPL-008", "Whirlpool WTW8127LC Top Load Washer", "Whirlpool", "Lavadora", "8273.10", 10, "5.3 cu.ft", "Cromo sombra", "69 x 110 x 70 cm", "65 kg", "High efficiency"),
    appliance("APPL-009", "LG TurboWash 360 WM4000HWA", "LG", "Lavadora", "6893.10", 12, "4.5 cu.ft", "Blanco", "69 x 99 x 77 cm", "85 kg", "Inverter Direct Drive"),
    appliance("APPL-010", "Samsung Bespoke Front Load Washer WF53BB8900AD", "Samsung", "Lavadora", "8969.10", 9, "5.3 cu.ft", "Gris oscuro", "69 x 99 x 86 cm", "103 kg", "AI OptiWash"),
    appliance("APPL-011", "LG DLEX4000W Electric Dryer", "LG", "Secadora", "6203.10", 7, "7.4 cu.ft", "Blanco", "69 x 99 x 77 cm", "58 kg", "Sensor Dry"),
    appliance("APPL-012", "Samsung DVE53BB8900D Electric Dryer", "Samsung", "Secadora", "7935.00", 6, "7.6 cu.ft", "Gris oscuro", "69 x 99 x 81 cm", "62 kg", "AI Smart Dial"),
    appliance("APPL-013", "KitchenAid Artisan KSM150PS Stand Mixer", "KitchenAid", "Batidora", "3443.10", 15, "4.8 L", "Rojo imperial", "36 x 22 x 35 cm", "10.5 kg", "325 W"),
    appliance("APPL-014", "Oster Pro 1200 Blender BLSTMB-CBG", "Oster", "Licuadora", "966.00", 24, "1.8 L", "Negro y vidrio", "20 x 22 x 39 cm", "3.2 kg", "1200 W"),
    appliance("APPL-015", "Ninja Foodi Power Blender SS401", "Ninja", "Licuadora", "2208.00", 16, "2.1 L", "Negro", "22 x 20 x 43 cm", "4.8 kg", "1600 W"),
    appliance("APPL-016", "Philips Airfryer XXL HD9650", "Philips", "Freidora de aire", "2415.00", 18, "1.4 kg", "Negro", "43 x 32 x 32 cm", "7.9 kg", "2225 W"),
    appliance("APPL-017", "Cosori TurboBlaze Air Fryer 6 Qt", "Cosori", "Freidora de aire", "1104.00", 22, "6 qt", "Gris oscuro", "30 x 30 x 33 cm", "5.2 kg", "1725 W"),
    appliance("APPL-018", "Instant Pot Duo 7-in-1 6 Qt", "Instant Pot", "Olla multifuncion", "966.00", 20, "5.7 L", "Acero inoxidable", "34 x 31 x 32 cm", "5.4 kg", "1000 W"),
    appliance("APPL-019", "DeLonghi Magnifica Evo ECAM29084SB", "DeLonghi", "Cafetera espresso", "6900.00", 8, "1.8 L", "Plata", "24 x 44 x 36 cm", "9.6 kg", "1450 W"),
    appliance("APPL-020", "Nespresso Vertuo Next", "Nespresso", "Cafetera capsulas", "1104.00", 21, "1.1 L", "Negro mate", "14 x 38 x 32 cm", "4 kg", "1260 W"),
    appliance("APPL-021", "Breville Barista Express BES870XL", "Breville", "Cafetera espresso", "5175.00", 9, "2 L", "Acero cepillado", "31 x 33 x 40 cm", "10.4 kg", "1600 W"),
    appliance("APPL-022", "Panasonic NN-SN966S Microwave", "Panasonic", "Microondas", "1863.00", 14, "2.2 cu.ft", "Acero inoxidable", "60 x 36 x 49 cm", "16 kg", "1250 W"),
    appliance("APPL-023", "Samsung MS14K6000AS Microwave", "Samsung", "Microondas", "1373.10", 18, "1.4 cu.ft", "Acero inoxidable", "56 x 31 x 43 cm", "16.8 kg", "1000 W"),
    appliance("APPL-024", "LG NeoChef LMC1575ST Microwave", "LG", "Microondas", "1511.10", 17, "1.5 cu.ft", "Acero inoxidable", "54 x 31 x 42 cm", "13 kg", "1200 W"),
    appliance("APPL-025", "Dyson V15 Detect Cordless Vacuum", "Dyson", "Aspiradora", "6210.00", 10, "Hasta 60 min", "Amarillo niquel", "126 x 25 x 26 cm", "3.1 kg", "Bateria recargable"),
    appliance("APPL-026", "iRobot Roomba j7 Plus", "iRobot", "Robot aspirador", "5520.00", 9, "Base Clean Base", "Grafito", "34 x 34 x 9 cm", "3.4 kg", "Bateria recargable"),
    appliance("APPL-027", "Roborock S8 Pro Ultra", "Roborock", "Robot aspirador", "11040.00", 7, "Base multifuncion", "Blanco", "35 x 35 x 9.6 cm", "4.7 kg", "Bateria recargable"),
    appliance("APPL-028", "Samsung Jet 90 Cordless Stick Vacuum", "Samsung", "Aspiradora", "4133.10", 12, "Hasta 60 min", "Titanio", "25 x 113 x 21 cm", "2.8 kg", "Bateria recargable"),
    appliance("APPL-029", "LG Dual Inverter Air Conditioner 12000 BTU", "LG", "Aire acondicionado", "4485.00", 12, "12000 BTU", "Blanco", "83 x 31 x 19 cm", "11 kg", "Dual Inverter"),
    appliance("APPL-030", "Midea U-Shaped Smart Inverter AC 12000 BTU", "Midea", "Aire acondicionado", "3795.00", 13, "12000 BTU", "Blanco", "56 x 49 x 34 cm", "26 kg", "Inverter"),
    appliance("APPL-031", "Bosch Serie 8 PXY875KW1E Induction Cooktop", "Bosch", "Encimera induccion", "8273.10", 5, "5 zonas", "Negro vidrio", "81 x 52 x 5 cm", "16 kg", "7400 W"),
    appliance("APPL-032", "Samsung Bespoke NE63BB871112 Electric Range", "Samsung", "Cocina electrica", "11730.00", 5, "6.3 cu.ft", "Blanco cristal", "76 x 93 x 73 cm", "82 kg", "Electric convection"),
    appliance("APPL-033", "LG InstaView LRGL5825F Gas Range", "LG", "Cocina a gas", "6900.00", 6, "5.8 cu.ft", "Acero inoxidable", "76 x 93 x 73 cm", "76 kg", "Gas convection"),
    appliance("APPL-034", "Vitamix 5200 Blender", "Vitamix", "Licuadora profesional", "3312.00", 12, "2 L", "Negro", "20 x 23 x 51 cm", "5 kg", "1380 W"),

    tv("TV-001", "Samsung QN90F Neo QLED 55", "Samsung", "9660.00", 10, "55 pulgadas", "Neo QLED Mini LED", "4K UHD", "144 Hz", "HDMI 2.1, Wi-Fi, Bluetooth"),
    tv("TV-002", "Samsung QN80H Neo QLED 65", "Samsung", "12420.00", 8, "65 pulgadas", "Neo QLED Mini LED", "4K UHD", "144 Hz", "HDMI 2.1, Wi-Fi, Bluetooth"),
    tv("TV-003", "Samsung S95H OLED 65", "Samsung", "22080.00", 6, "65 pulgadas", "OLED", "4K UHD", "165 Hz", "HDMI 2.1, Wi-Fi, Bluetooth"),
    tv("TV-004", "Samsung S90H OLED 55", "Samsung", "15180.00", 7, "55 pulgadas", "OLED", "4K UHD", "165 Hz", "HDMI 2.1, Wi-Fi, Bluetooth"),
    tv("TV-005", "Samsung The Frame Pro 65 LS03FW", "Samsung", "16560.00", 6, "65 pulgadas", "Neo QLED estilo marco", "4K UHD", "144 Hz", "HDMI, Wi-Fi, One Connect"),
    tv("TV-006", "Samsung The Frame 55 LS03D", "Samsung", "11040.00", 9, "55 pulgadas", "QLED Art Mode", "4K UHD", "120 Hz", "HDMI, Wi-Fi, Bluetooth"),
    tv("TV-007", "LG OLED evo C4 55", "LG", "10350.00", 10, "55 pulgadas", "OLED evo", "4K UHD", "144 Hz", "HDMI 2.1, Wi-Fi, Bluetooth"),
    tv("TV-008", "LG OLED evo G4 65", "LG", "19320.00", 6, "65 pulgadas", "OLED evo MLA", "4K UHD", "144 Hz", "HDMI 2.1, Wi-Fi, Bluetooth"),
    tv("TV-009", "LG OLED evo C5 65", "LG", "17940.00", 7, "65 pulgadas", "OLED evo", "4K UHD", "144 Hz", "HDMI 2.1, Wi-Fi, Bluetooth"),
    tv("TV-010", "LG QNED90T MiniLED 65", "LG", "11730.00", 8, "65 pulgadas", "QNED Mini LED", "4K UHD", "120 Hz", "HDMI, Wi-Fi, Bluetooth"),
    tv("TV-011", "LG UHD UT8000 55", "LG", "4140.00", 14, "55 pulgadas", "LED UHD", "4K UHD", "60 Hz", "HDMI, Wi-Fi, Bluetooth"),
    tv("TV-012", "Sony BRAVIA 9 Mini LED 65", "Sony", "24840.00", 5, "65 pulgadas", "Mini LED XR", "4K UHD", "120 Hz", "HDMI 2.1, Google TV"),
    tv("TV-013", "Sony BRAVIA 8 OLED 55", "Sony", "15180.00", 7, "55 pulgadas", "OLED XR", "4K UHD", "120 Hz", "HDMI 2.1, Google TV"),
    tv("TV-014", "Sony A95L QD-OLED 65", "Sony", "26220.00", 4, "65 pulgadas", "QD-OLED", "4K UHD", "120 Hz", "HDMI 2.1, Google TV"),
    tv("TV-015", "Sony X90L Full Array LED 65", "Sony", "9660.00", 9, "65 pulgadas", "Full Array LED", "4K UHD", "120 Hz", "HDMI 2.1, Google TV"),
    tv("TV-016", "TCL QM8 Mini LED 65", "TCL", "9660.00", 9, "65 pulgadas", "QD-Mini LED", "4K UHD", "144 Hz", "HDMI 2.1, Google TV"),
    tv("TV-017", "TCL QM7 QD-Mini LED 55", "TCL", "6203.10", 12, "55 pulgadas", "QD-Mini LED", "4K UHD", "144 Hz", "HDMI 2.1, Google TV"),
    tv("TV-018", "TCL Q7 QLED 55", "TCL", "4823.10", 13, "55 pulgadas", "QLED", "4K UHD", "120 Hz", "HDMI, Google TV"),
    tv("TV-019", "Hisense U8N Mini LED 65", "Hisense", "8963.10", 10, "65 pulgadas", "Mini LED Pro", "4K UHD", "144 Hz", "HDMI 2.1, Google TV"),
    tv("TV-020", "Hisense U7N Mini LED 55", "Hisense", "5513.10", 13, "55 pulgadas", "Mini LED", "4K UHD", "144 Hz", "HDMI, Google TV"),
    tv("TV-021", "Hisense U6N Mini LED 50", "Hisense", "4133.10", 15, "50 pulgadas", "Mini LED", "4K UHD", "60 Hz", "HDMI, Google TV"),
    tv("TV-022", "Philips OLED Plus 908 55", "Philips", "13793.10", 5, "55 pulgadas", "OLED Ambilight", "4K UHD", "120 Hz", "HDMI 2.1, Google TV"),
    tv("TV-023", "Philips The One 55PUS8808", "Philips", "6210.00", 8, "55 pulgadas", "LED Ambilight", "4K UHD", "120 Hz", "HDMI, Google TV"),
    tv("TV-024", "Panasonic Z95A OLED 65", "Panasonic", "22080.00", 4, "65 pulgadas", "OLED MLA", "4K UHD", "144 Hz", "HDMI 2.1, Fire TV"),
    tv("TV-025", "Panasonic W95A Mini LED 65", "Panasonic", "15180.00", 5, "65 pulgadas", "Mini LED", "4K UHD", "144 Hz", "HDMI 2.1, Fire TV"),
    tv("TV-026", "Xiaomi TV A Pro 55", "Xiaomi", "3588.00", 16, "55 pulgadas", "QLED", "4K UHD", "60 Hz", "HDMI, Wi-Fi, Bluetooth"),
    tv("TV-027", "Xiaomi TV Max 86", "Xiaomi", "11730.00", 4, "86 pulgadas", "QLED", "4K UHD", "120 Hz", "HDMI 2.1, Google TV"),
    tv("TV-028", "Roku Plus Series QLED 55", "Roku", "4133.10", 14, "55 pulgadas", "QLED", "4K UHD", "60 Hz", "HDMI, Roku OS"),
    tv("TV-029", "TCL S5 4K UHD 43", "TCL", "2415.00", 20, "43 pulgadas", "LED UHD", "4K UHD", "60 Hz", "HDMI, Google TV"),
    tv("TV-030", "Samsung Crystal UHD DU8000 50", "Samsung", "3795.00", 13, "50 pulgadas", "Crystal UHD LED", "4K UHD", "60 Hz", "HDMI, Tizen"),
    tv("TV-031", "LG StanbyME 27", "LG", "6900.00", 7, "27 pulgadas", "LED tactil portatil", "Full HD", "60 Hz", "Wi-Fi, Bluetooth, bateria"),
    tv("TV-032", "Samsung Odyssey Ark 55", "Samsung", "20700.00", 4, "55 pulgadas", "Quantum Mini LED curvo", "4K UHD", "165 Hz", "HDMI 2.1, DisplayPort"),

    console("CON-001", "PlayStation 5 Pro 2TB", "Sony", "7590.00", 10, "2TB SSD", "4K / 120 fps compatible", "DualSense", "Wi-Fi 7, Ethernet, Bluetooth", "38.8 x 8.9 x 21.6 cm"),
    console("CON-002", "PlayStation 5 Slim Disc 1TB", "Sony", "4823.10", 14, "1TB SSD", "4K / 120 fps compatible", "DualSense", "Wi-Fi, Ethernet, Bluetooth", "35.8 x 9.6 x 21.6 cm"),
    console("CON-003", "PlayStation 5 Slim Digital 1TB", "Sony", "4133.10", 12, "1TB SSD", "4K / 120 fps compatible", "DualSense", "Wi-Fi, Ethernet, Bluetooth", "35.8 x 8 x 21.6 cm"),
    console("CON-004", "Xbox Series X 1TB Carbon Black", "Microsoft", "4823.10", 12, "1TB NVMe SSD", "True 4K / hasta 120 fps", "Xbox Wireless Controller", "Wi-Fi, Ethernet, HDMI 2.1", "15.1 x 15.1 x 30.1 cm"),
    console("CON-005", "Xbox Series X 2TB Galaxy Black", "Microsoft", "6203.10", 7, "2TB NVMe SSD", "True 4K / hasta 120 fps", "Xbox Wireless Controller", "Wi-Fi, Ethernet, HDMI 2.1", "15.1 x 15.1 x 30.1 cm"),
    console("CON-006", "Xbox Series S 1TB Carbon Black", "Microsoft", "3105.00", 16, "1TB SSD", "1440p / hasta 120 fps", "Xbox Wireless Controller", "Wi-Fi, Ethernet, HDMI", "27.5 x 15.1 x 6.5 cm"),
    console("CON-007", "Nintendo Switch 2", "Nintendo", "4133.10", 18, "256GB + microSD Express", "4K 60 fps en TV mode", "Joy-Con 2", "Wi-Fi 6, Bluetooth, USB-C", "27.2 x 11.4 x 1.4 cm"),
    console("CON-008", "Nintendo Switch OLED", "Nintendo", "2622.00", 20, "64GB + microSD", "1080p en TV mode", "Joy-Con", "Wi-Fi, Bluetooth, USB-C", "24.2 x 10.2 x 1.4 cm"),
    console("CON-009", "Nintendo Switch Lite", "Nintendo", "1656.00", 22, "32GB + microSD", "720p portatil", "Integrados", "Wi-Fi, Bluetooth, USB-C", "20.8 x 9.1 x 1.4 cm"),
    console("CON-010", "Steam Deck OLED 1TB", "Valve", "5175.00", 10, "1TB NVMe SSD", "1280 x 800 HDR OLED", "Integrados", "Wi-Fi 6E, Bluetooth, USB-C", "29.8 x 11.7 x 4.9 cm"),
    console("CON-011", "ASUS ROG Ally X", "ASUS", "6893.10", 9, "1TB SSD", "1080p 120 Hz", "Integrados", "Wi-Fi 6E, Bluetooth, USB-C", "28 x 11.1 x 3.7 cm"),
    console("CON-012", "Lenovo Legion Go", "Lenovo", "6203.10", 8, "1TB SSD", "8.8 pulgadas QHD+ 144 Hz", "Integrados desmontables", "Wi-Fi 6E, Bluetooth, USB-C", "29.9 x 13.1 x 4.1 cm"),
    console("CON-013", "Meta Quest 3 512GB", "Meta", "4823.10", 11, "512GB", "VR 2064 x 2208 por ojo", "Touch Plus", "Wi-Fi 6E, Bluetooth", "18.4 x 16 x 9.8 cm"),
    console("CON-014", "PlayStation Portal Remote Player", "Sony", "1725.00", 15, "Uso remoto PS5", "1080p 60 fps", "Controles integrados", "Wi-Fi", "33.7 x 15 x 9.5 cm"),

    electronic("ELEC-001", "Apple iPhone 16 Pro Max 256GB", "Apple", "Smartphone", "11040.00", 11, "Pantalla 6.9 pulgadas Super Retina XDR", "256GB", "Titanio natural", "5G, Wi-Fi 7, USB-C", "16.3 x 7.8 x 0.83 cm"),
    electronic("ELEC-002", "Samsung Galaxy S25 Ultra 256GB", "Samsung", "Smartphone", "10350.00", 12, "Pantalla 6.9 pulgadas Dynamic AMOLED", "256GB", "Titanium Black", "5G, Wi-Fi 7, USB-C", "16.2 x 7.8 x 0.82 cm"),
    electronic("ELEC-003", "Google Pixel 9 Pro 128GB", "Google", "Smartphone", "7590.00", 10, "Pantalla 6.3 pulgadas OLED", "128GB", "Obsidian", "5G, Wi-Fi 7, USB-C", "15.2 x 7.2 x 0.85 cm"),
    electronic("ELEC-004", "Xiaomi 14 Ultra 512GB", "Xiaomi", "Smartphone", "8273.10", 9, "Pantalla 6.73 pulgadas AMOLED", "512GB", "Negro", "5G, Wi-Fi 7, USB-C", "16.1 x 7.5 x 0.92 cm"),
    electronic("ELEC-005", "Apple iPad Pro 13 M4 256GB", "Apple", "Tablet", "11040.00", 8, "Pantalla 13 pulgadas Ultra Retina XDR", "256GB", "Plata", "Wi-Fi 6E, USB-C", "28.2 x 21.6 x 0.51 cm"),
    electronic("ELEC-006", "Samsung Galaxy Tab S10 Ultra 256GB", "Samsung", "Tablet", "8963.10", 7, "Pantalla 14.6 pulgadas Dynamic AMOLED", "256GB", "Moonstone Gray", "Wi-Fi 7, USB-C", "32.6 x 20.9 x 0.54 cm"),
    electronic("ELEC-007", "Apple MacBook Air 13 M4 256GB", "Apple", "Laptop", "8963.10", 7, "13.6 pulgadas Liquid Retina", "256GB SSD / 16GB RAM", "Medianoche", "Wi-Fi 6E, Thunderbolt", "30.4 x 21.5 x 1.13 cm"),
    electronic("ELEC-008", "Dell XPS 13 9340", "Dell", "Laptop", "10343.10", 6, "13.4 pulgadas InfinityEdge", "512GB SSD / 16GB RAM", "Platinum", "Wi-Fi 7, Thunderbolt 4", "29.5 x 19.9 x 1.53 cm"),
    electronic("ELEC-009", "Lenovo ThinkPad X1 Carbon Gen 12", "Lenovo", "Laptop", "13793.10", 5, "14 pulgadas OLED opcional", "1TB SSD / 32GB RAM", "Negro", "Wi-Fi 6E, Thunderbolt 4", "31.3 x 21.5 x 1.5 cm"),
    electronic("ELEC-010", "ASUS Zenbook 14 OLED UX3405", "ASUS", "Laptop", "8273.10", 7, "14 pulgadas OLED 3K", "1TB SSD / 16GB RAM", "Azul ponder", "Wi-Fi 6E, Thunderbolt 4", "31.2 x 22 x 1.49 cm"),
    electronic("ELEC-011", "Apple AirPods Pro 2 USB-C", "Apple", "Audifonos", "2063.10", 25, "In-ear con cancelacion activa", "Estuche USB-C", "Blanco", "Bluetooth 5.3", "Estuche 6.1 x 4.5 x 2.2 cm"),
    electronic("ELEC-012", "Sony WH-1000XM5", "Sony", "Audifonos", "2753.10", 18, "Over-ear con cancelacion activa", "Hasta 30 horas", "Negro", "Bluetooth, USB-C, 3.5 mm", "25 x 18 x 8 cm"),
    electronic("ELEC-013", "Bose QuietComfort Ultra Headphones", "Bose", "Audifonos", "3443.10", 14, "Over-ear con audio espacial", "Hasta 24 horas", "Negro", "Bluetooth, USB-C, 3.5 mm", "19.5 x 14 x 5 cm"),
    electronic("ELEC-014", "JBL Flip 6", "JBL", "Parlante bluetooth", "897.00", 26, "Parlante portatil IP67", "Hasta 12 horas", "Negro", "Bluetooth 5.1, USB-C", "17.8 x 6.8 x 7.2 cm"),
    electronic("ELEC-015", "JBL Charge 5", "JBL", "Parlante bluetooth", "1311.00", 21, "Parlante portatil IP67", "Hasta 20 horas", "Azul", "Bluetooth 5.1, USB-C", "22.3 x 9.6 x 9.4 cm"),
    electronic("ELEC-016", "Sony SRS-XB100", "Sony", "Parlante bluetooth", "414.00", 28, "Mini parlante IP67", "Hasta 16 horas", "Azul", "Bluetooth, USB-C", "7.6 x 9.5 x 7.6 cm"),
    electronic("ELEC-017", "GoPro HERO13 Black", "GoPro", "Camara de accion", "3443.10", 12, "Video 5.3K", "MicroSD", "Negro", "Wi-Fi, Bluetooth, USB-C", "7.2 x 5.1 x 3.4 cm"),
    electronic("ELEC-018", "DJI Osmo Action 5 Pro", "DJI", "Camara de accion", "3105.00", 11, "Video 4K HDR", "47GB interno + microSD", "Negro", "Wi-Fi, Bluetooth, USB-C", "7.1 x 4.4 x 3.3 cm"),
    electronic("ELEC-019", "DJI Mini 4 Pro Fly More Combo", "DJI", "Drone", "8273.10", 8, "Camara 4K HDR", "MicroSD", "Gris", "OcuSync, USB-C", "14.8 x 9.4 x 6.4 cm plegado"),
    electronic("ELEC-020", "Canon EOS R50 RF-S 18-45mm", "Canon", "Camara mirrorless", "5513.10", 9, "Sensor APS-C 24.2 MP", "SD UHS-I", "Negro", "Wi-Fi, Bluetooth, USB-C", "11.6 x 8.6 x 6.9 cm"),
    electronic("ELEC-021", "Sony ZV-E10 II 16-50mm", "Sony", "Camara mirrorless", "7583.10", 8, "Sensor APS-C 26 MP", "SD UHS-II", "Negro", "Wi-Fi, Bluetooth, USB-C", "11.5 x 6.7 x 5.4 cm"),
    electronic("ELEC-022", "Logitech MX Master 3S", "Logitech", "Mouse", "828.00", 30, "Mouse ergonomico silencioso", "Recargable USB-C", "Grafito", "Bluetooth, Logi Bolt", "12.5 x 8.4 x 5.1 cm"),
    electronic("ELEC-023", "Logitech MX Keys S", "Logitech", "Teclado", "828.00", 24, "Teclado bajo perfil retroiluminado", "Recargable USB-C", "Grafito", "Bluetooth, Logi Bolt", "43.0 x 13.2 x 2.0 cm"),
    electronic("ELEC-024", "Samsung T9 Portable SSD 2TB", "Samsung", "Almacenamiento", "1725.00", 20, "SSD portatil USB 3.2 Gen 2x2", "2TB", "Negro", "USB-C", "8.8 x 6.0 x 1.4 cm"),
    electronic("ELEC-025", "SanDisk Extreme Portable SSD 2TB", "SanDisk", "Almacenamiento", "1518.00", 22, "SSD portatil resistente IP65", "2TB", "Negro y naranja", "USB-C", "10.1 x 5.2 x 1.0 cm"),
    electronic("ELEC-026", "Anker 737 Power Bank 24000mAh", "Anker", "Bateria externa", "1104.00", 20, "Power bank 140W", "24000mAh", "Negro", "USB-C, USB-A", "15.6 x 5.5 x 5.0 cm"),
    electronic("ELEC-027", "Anker Nano USB-C Charger 65W", "Anker", "Cargador", "345.00", 35, "Cargador GaN compacto", "65W", "Blanco", "USB-C", "3.6 x 3.2 x 4.1 cm"),
    electronic("ELEC-028", "Apple Watch Series 10 46mm", "Apple", "Smartwatch", "4485.00", 13, "Pantalla Retina LTPO OLED", "GPS", "Aluminio negro", "Wi-Fi, Bluetooth, NFC", "4.6 x 3.9 x 0.97 cm"),
    electronic("ELEC-029", "Samsung Galaxy Watch Ultra LTE", "Samsung", "Smartwatch", "4485.00", 11, "Pantalla Super AMOLED", "32GB", "Titanium Gray", "LTE, Wi-Fi, Bluetooth, NFC", "4.7 x 4.7 x 1.2 cm"),
    electronic("ELEC-030", "Garmin Forerunner 965", "Garmin", "Smartwatch deportivo", "4133.10", 10, "Pantalla AMOLED", "32GB", "Negro", "GPS multibanda, Bluetooth, Wi-Fi", "4.7 x 4.7 x 1.3 cm"),
    electronic("ELEC-031", "Amazon Kindle Paperwhite 2024 16GB", "Amazon", "E-reader", "1373.10", 18, "Pantalla 7 pulgadas e-ink", "16GB", "Negro", "Wi-Fi, USB-C", "17.7 x 12.7 x 0.78 cm"),
    electronic("ELEC-032", "Meta Quest 3S 256GB", "Meta", "Realidad virtual", "3443.10", 12, "Visor VR mixto", "256GB", "Blanco", "Wi-Fi 6E, Bluetooth, USB-C", "19.3 x 16 x 9.8 cm"),
    electronic("ELEC-033", "Google Nest Hub 2nd Gen", "Google", "Pantalla inteligente", "897.00", 20, "Pantalla 7 pulgadas", "Asistente Google", "Chalk", "Wi-Fi, Bluetooth", "17.7 x 12.0 x 6.9 cm"),
    electronic("ELEC-034", "Amazon Echo Show 8 3rd Gen", "Amazon", "Pantalla inteligente", "1173.00", 18, "Pantalla 8 pulgadas HD", "Alexa", "Negro", "Wi-Fi, Bluetooth", "20.0 x 13.9 x 10.6 cm"),
    electronic("ELEC-035", "TP-Link Deco XE75 Mesh WiFi 6E 3-Pack", "TP-Link", "Redes", "2415.00", 12, "Router mesh tri-banda", "Hasta 7200 Mbps", "Blanco", "Wi-Fi 6E, Ethernet", "10.5 x 10.5 x 17 cm"),
    electronic("ELEC-036", "Ubiquiti UniFi U6 Plus Access Point", "Ubiquiti", "Redes", "966.00", 16, "Punto de acceso Wi-Fi 6", "2.4/5 GHz", "Blanco", "PoE, Ethernet", "16 x 16 x 3.3 cm"),
    electronic("ELEC-037", "Samsung Galaxy Buds3 Pro", "Samsung", "Audifonos", "1725.00", 22, "In-ear con cancelacion activa", "Estuche USB-C", "Plateado", "Bluetooth 5.4", "Estuche 5.8 x 4.8 x 2.5 cm"),
    electronic("ELEC-038", "Xiaomi Smart Band 9", "Xiaomi", "Wearable", "414.00", 30, "Pantalla AMOLED 1.62 pulgadas", "Bateria hasta 21 dias", "Negro", "Bluetooth", "4.7 x 2.2 x 1.1 cm"),
]


class Command(BaseCommand):
    help = "Borra el catalogo anterior y carga productos reales de tecnologia con imagenes."

    @transaction.atomic
    def handle(self, *args, **options):
        deleted_payments = Payment.objects.count()
        deleted_orders = Order.objects.count()
        deleted_products = Product.objects.count()

        Payment.objects.all().delete()
        OrderItem.objects.all().delete()
        Order.objects.all().delete()
        InventoryMovement.objects.all().delete()
        InventoryLocation.objects.all().delete()
        Product.objects.all().delete()
        ImportBatch.objects.all().delete()

        batch = ImportBatch.objects.create(
            source_file="catalogo_real_demo",
            original_filename="Catalogo real demo TUMOMITO",
            total_rows=len(PRODUCTS),
            total_products=len(PRODUCTS),
            created_products=len(PRODUCTS),
        )

        created = []
        for source_product_data in PRODUCTS:
            product_data = source_product_data.copy()
            stock = product_data.pop("stock_total")
            product = Product.objects.create(
                **product_data,
                stock_total=stock,
                active=stock > 0,
                available_for_sale=stock > 0 and product_data["price"] > 0,
                source_sheet=product_data["category"],
                raw_payload={
                    "seed": "catalogo_real_demo",
                    "image_provider": "Bing thumbnail query by product name",
                },
                import_batch=batch,
            )
            showroom = max(1, stock // 4)
            warehouse = max(0, stock - showroom)
            InventoryLocation.objects.create(
                product=product,
                warehouse=warehouse,
                showroom=showroom,
                reception=0,
                separated=0,
            )
            InventoryMovement.objects.create(
                product=product,
                import_batch=batch,
                movement_type=InventoryMovement.MOVEMENT_INITIAL_LOAD,
                quantity=stock,
                note="Carga inicial catalogo real demo",
            )
            created.append(product)

        self.stdout.write(
            self.style.SUCCESS(
                f"Catalogo regenerado: {len(created)} productos. "
                f"Eliminados previamente: {deleted_products} productos, {deleted_orders} pedidos, "
                f"{deleted_payments} pagos demo."
            )
        )
