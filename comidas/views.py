from pathlib import Path
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import Max, Prefetch
from django.http import Http404
import qrcode
from qrcode.image.svg import SvgPathImage
from django.utils.safestring import mark_safe
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.utils import timezone

from .cola_circular import ColaCircular
from .forms import CheckoutForm, DireccionForm, InicioSesionForm, PerfilForm, RegistroForm
from .models import Direccion, Favorito, ItemPedido, Pedido, Perfil
from .pila import Pila


def _pedido_desde_token_pago(token):
    try:
        datos = signing.loads(token, salt="comidas.pago-demo.qr", max_age=900)
        return Pedido.objects.get(pk=datos["pedido_id"], usuario_id=datos["user_id"])
    except (signing.BadSignature, signing.SignatureExpired, KeyError, TypeError, ValueError, Pedido.DoesNotExist):
        raise Http404("El enlace de demostración venció o no es válido.")


# Puedes cambiar estos platos, textos y archivos por los reales.
# Datos de muestra: reemplaza por los valores reales de cada producto.
MENUS = {
    "almuerzo": [
        {
            "nombre": 'Salmón con papas y espárragos',
            "imagen": "comidas/img/almuerzos/promociones/001.jpg",
            "descripcion": 'Salmón dorado acompañado de papas y espárragos.',
            "precio": '24.00',
            "precio_regular": '28.00',
            "ingredientes": ['Espárragos', 'Papas', 'Salmón', 'Vainitas'],
            "calificacion": '4.8',
            "seccion_inicio": "promociones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 18,
            "raciones_meta": 30,
            "calorias": '520 kcal',
            "proteina": '36 g',
            "carbohidratos": '48 cho',
        },
        {
            "nombre": 'Salmón al limón con papas',
            "imagen": "comidas/img/almuerzos/promociones/002.jpg",
            "descripcion": 'Salmón a la plancha con limón, papas y ensalada fresca.',
            "precio": '23.00',
            "precio_regular": '27.00',
            "ingredientes": ['Lechuga', 'Limón', 'Papas', 'Pepino', 'Salmón', 'Tomate'],
            "calificacion": '4.7',
            "seccion_inicio": "promociones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 20,
            "raciones_meta": 30,
            "calorias": '490 kcal',
            "proteina": '35 g',
            "carbohidratos": '46 cho',
        },
        {
            "nombre": 'Salmón con papas y tomate',
            "imagen": "comidas/img/almuerzos/promociones/003.jpg",
            "descripcion": 'Filete de salmón con papas, tomate cherry y hierbas.',
            "precio": '22.00',
            "precio_regular": '25.00',
            "ingredientes": ['Albahaca', 'Limón', 'Papas', 'Perejil', 'Salmón', 'Tomate cherry'],
            "calificacion": '4.9',
            "seccion_inicio": "promociones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 16,
            "raciones_meta": 30,
            "calorias": '470 kcal',
            "proteina": '34 g',
            "carbohidratos": '44 cho',
        },
        {
            "nombre": 'Bowl de pollo, quinua y palta',
            "imagen": "comidas/img/almuerzos/promociones/004.jpg",
            "descripcion": 'Pollo a la plancha servido con quinua, palta y vegetales.',
            "precio": '18.00',
            "precio_regular": '21.00',
            "ingredientes": ['Culantro', 'Lechuga', 'Palta', 'Pechuga de pollo', 'Quinua', 'Tomate'],
            "calificacion": '4.6',
            "seccion_inicio": "promociones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 22,
            "raciones_meta": 30,
            "calorias": '460 kcal',
            "proteina": '32 g',
            "carbohidratos": '42 cho',
        },
        {
            "nombre": 'Bowl de salmón y arroz',
            "imagen": "comidas/img/almuerzos/promociones/005.jpg",
            "descripcion": 'Salmón glaseado con arroz, palta y vegetales frescos.',
            "precio": '22.00',
            "precio_regular": '26.00',
            "ingredientes": ['Arroz', 'Cebolla morada', 'Culantro', 'Palta', 'Pepino', 'Pollo', 'Zanahoria'],
            "calificacion": '4.8',
            "seccion_inicio": "promociones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 17,
            "raciones_meta": 30,
            "calorias": '540 kcal',
            "proteina": '31 g',
            "carbohidratos": '62 cho',
        },
        {
            "nombre": 'Ensalada de pollo y quinua',
            "imagen": "comidas/img/almuerzos/cercanos-para-ti/006.jpg",
            "descripcion": 'Pollo, quinua, palta, choclo y vegetales frescos.',
            "precio": '17.00',
            "ingredientes": ['Albahaca', 'Choclo', 'Lechuga', 'Limón', 'Palta', 'Pollo', 'Quinua', 'Tomate'],
            "calificacion": '4.7',
            "seccion_inicio": "cercanos",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 24,
            "raciones_meta": 30,
            "calorias": '430 kcal',
            "proteina": '32 g',
            "carbohidratos": '43 cho',
        },
        {
            "nombre": 'Bowl de pollo y garbanzos',
            "imagen": "comidas/img/almuerzos/cercanos-para-ti/007.jpg",
            "descripcion": 'Pollo a la plancha con garbanzos, quinua y palta.',
            "precio": '17.00',
            "ingredientes": ['Aceite', 'Garbanzos', 'Palta', 'Pechuga de pollo', 'Quinua', 'Tomate'],
            "calificacion": '4.5',
            "seccion_inicio": "cercanos",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 21,
            "raciones_meta": 30,
            "calorias": '490 kcal',
            "proteina": '38 g',
            "carbohidratos": '52 cho',
        },
        {
            "nombre": 'Bowl de pollo con vegetales',
            "imagen": "comidas/img/almuerzos/cercanos-para-ti/008.jpg",
            "descripcion": 'Pollo con quinua, col morada, pepino, tomate y palta.',
            "precio": '17.00',
            "ingredientes": ['Col morada', 'Pepino', 'Pollo', 'Quinua', 'Rabanito', 'Tomate'],
            "calificacion": '4.6',
            "seccion_inicio": "cercanos",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 19,
            "raciones_meta": 30,
            "calorias": '440 kcal',
            "proteina": '33 g',
            "carbohidratos": '45 cho',
        },
        {
            "nombre": 'Wrap de verduras y hummus',
            "imagen": "comidas/img/almuerzos/cercanos-para-ti/009.jpg",
            "descripcion": 'Tortilla rellena de hummus, hojas verdes y vegetales.',
            "precio": '14.00',
            "ingredientes": ['Espinaca', 'Hummus', 'Lechuga', 'Pimiento', 'Tortilla', 'Zanahoria'],
            "calificacion": '4.8',
            "seccion_inicio": "cercanos",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 23,
            "raciones_meta": 30,
            "calorias": '390 kcal',
            "proteina": '12 g',
            "carbohidratos": '48 cho',
        },
        {
            "nombre": 'Brochetas de pollo y verduras',
            "imagen": "comidas/img/almuerzos/cercanos-para-ti/010.jpg",
            "descripcion": 'Brochetas a la parrilla con pollo, pimiento y cebolla.',
            "precio": '16.00',
            "ingredientes": ['Cebolla', 'Pimiento', 'Pollo', 'Zapallito italiano'],
            "calificacion": '4.7',
            "seccion_inicio": "cercanos",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 20,
            "raciones_meta": 30,
            "calorias": '420 kcal',
            "proteina": '30 g',
            "carbohidratos": '28 cho',
        },
        {
            "nombre": 'Ensalada fresca con fresas',
            "imagen": "comidas/img/almuerzos/recomendaciones/011.jpg",
            "descripcion": 'Hojas frescas con fresas, tomate y trozos de fruta.',
            "precio": '13.00',
            "ingredientes": ['Fresas', 'Lechuga', 'Mango', 'Tomate'],
            "calificacion": '4.4',
            "seccion_inicio": "recomendaciones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 18,
            "raciones_meta": 30,
            "calorias": '220 kcal',
            "proteina": '5 g',
            "carbohidratos": '34 cho',
        },
        {
            "nombre": 'Causa rellena con pollo',
            "imagen": "comidas/img/almuerzos/recomendaciones/012.jpg",
            "descripcion": 'Causa de papa amarilla rellena con pollo y verduras.',
            "precio": '14.00',
            "ingredientes": ['Arvejas', 'Huevo', 'Papa', 'Perejil', 'Pollo', 'Zanahoria'],
            "calificacion": '4.9',
            "seccion_inicio": "recomendaciones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 22,
            "raciones_meta": 30,
            "calorias": '360 kcal',
            "proteina": '16 g',
            "carbohidratos": '42 cho',
        },
        {
            "nombre": 'Empanadas de carne',
            "imagen": "comidas/img/almuerzos/recomendaciones/013.jpg",
            "descripcion": 'Empanadas horneadas rellenas de carne sazonada.',
            "precio": '12.00',
            "ingredientes": ['Carne molida', 'Masa', 'Perejil'],
            "calificacion": '4.6',
            "seccion_inicio": "recomendaciones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 25,
            "raciones_meta": 30,
            "calorias": '310 kcal',
            "proteina": '10 g',
            "carbohidratos": '35 cho',
        },
        {
            "nombre": 'Ensalada de pollo y palta',
            "imagen": "comidas/img/almuerzos/recomendaciones/014.jpg",
            "descripcion": 'Pollo a la plancha con quinua, palta, choclo y lechuga.',
            "precio": '17.00',
            "ingredientes": ['Choclo', 'Lechuga', 'Palta', 'Pechuga de pollo', 'Quinua', 'Tomate'],
            "calificacion": '4.8',
            "seccion_inicio": "recomendaciones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 21,
            "raciones_meta": 30,
            "calorias": '430 kcal',
            "proteina": '32 g',
            "carbohidratos": '44 cho',
        },
        {
            "nombre": 'Rollitos de pan con verduras',
            "imagen": "comidas/img/almuerzos/recomendaciones/015.jpg",
            "descripcion": 'Rollitos de pan rellenos con vegetales y choclo.',
            "precio": '11.00',
            "ingredientes": ['Arvejas', 'Pan', 'Pimiento'],
            "calificacion": '4.3',
            "seccion_inicio": "recomendaciones",
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 16,
            "raciones_meta": 30,
            "calorias": '280 kcal',
            "proteina": '8 g',
            "carbohidratos": '42 cho',
        },
    ],
    
    "ensalada": [
        {
            "nombre": 'Ensalada de atún',
            "imagen": 'comidas/img/ensaladas/ensalada1.jpg',
            "descripcion": 'Atún con lechuga, tomate, huevo y vegetales verdes.',
            "precio": '12.00',
            "ingredientes": ['Aceitunas', 'Atún', 'Huevo', 'Lechuga', 'Tomate', 'Vainitas'],
            "carbohidratos": '18 cho',
            "proteina": '22 g',
            "calorias": '290 kcal',
            "calificacion": '4.8',
            
            "platos_listos": 20,
            "raciones_meta": 35,
        },
        {
            "nombre": 'Ensalada de palta y tomate',
            "imagen": 'comidas/img/ensaladas/ensalada2.jpg',
            "descripcion": 'Palta y tomate sobre hojas de rúcula con semillas.',
            "precio": '11.00',
            "ingredientes": ['Palta', 'Rúcula', 'Semillas de girasol', 'Tomate'],
            "carbohidratos": '20 cho',
            "proteina": '6 g',
            "calorias": '250 kcal',
            "calificacion": '4.6',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 18,
            "raciones_meta": 40,
        },
        {
            "nombre": 'Ensalada de tofu y vegetales',
            "imagen": 'comidas/img/ensaladas/ensalada3.jpg',
            "descripcion": 'Tofu con col morada, pepino, zanahoria y pimiento.',
            "precio": '13.00',
            "ingredientes": ['Col morada', 'Culantro', 'Limón', 'Maní', 'Pepino', 'Pimiento', 'Tofu', 'Zanahoria'],
            "carbohidratos": '34 cho',
            "proteina": '18 g',
            "calorias": '390 kcal',
            "calificacion": '4.7',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 16,
            "raciones_meta": 25,
        },
    ],

    "sopa": [
        {
            "nombre": 'Patasca',
            "imagen": 'comidas/img/sopas/sopa1.jpg',
            "descripcion": 'Contundente y reconfortante caldo de mote con carne y hierbabuena.',
            "precio": '12.00',
            "ingredientes": ['Culantro', 'Maíz', 'Pollo'],
            "carbohidratos": '35 cho',
            "proteina": '30 g',
            "calorias": '380 kcal',
            "calificacion": '4.8',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 20,
            "raciones_meta": 50,
        },
        {
            "nombre": 'Sopa de verduras',
            "imagen": 'comidas/img/sopas/sopa2.jpg',
            "descripcion": 'Sopa ligera con verduras y trozos de papa.',
            "precio": '10.00',
            "ingredientes": ['Arvejas', 'Cebolla', 'Papas', 'Zanahoria'],
            "carbohidratos": '32 cho',
            "proteina": '7 g',
            "calorias": '210 kcal',
            "calificacion": '4.5',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 24,
            "raciones_meta": 50,
        },
        {
            "nombre": 'Sopas caseras variadas',
            "imagen": 'comidas/img/sopas/sopa3.jpg',
            "descripcion": 'Selección de sopas caseras servidas calientes.',
            "precio": '12.00',
            "ingredientes": ['Por confirmar'],
            "carbohidratos": '40 cho',
            "proteina": '18 g',
            "calorias": '350 kcal',
            "calificacion": '4.6',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 15,
            "raciones_meta": 42,
        },
    ],

    "bebida": [
        {
            "nombre": 'Emoliente',
            "imagen": 'comidas/img/bebidas/bebida1.jpg',
            "descripcion": 'Bebida tradicional servida caliente o fría, acompañada de limón.',
            "precio": '5.00',
            "ingredientes": ['Agua', 'Alfalfa', 'Azúcar', 'Boldo', 'Cebada tostada', 'Cola de caballo', 'Hierba luisa', 'Limón', 'Linaza', 'Llantén'],
            "carbohidratos": '25 cho',
            "proteina": '1 g',
            "calorias": '100 kcal',
            "calificacion": '4.4',
            "volumen_porcion_ml": '300',
            "disponibles_litros": '8',
            "meta_litros": '12',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 25,
            "raciones_meta": 50,
        },
        {
            "nombre": 'Agua de manzana',
            "imagen": 'comidas/img/bebidas/bebida2.jpg',
            "descripcion": 'Bebida fría preparada con manzana y agua.',
            "precio": '6.00',
            "ingredientes": ['Agua', 'Manzana'],
            "carbohidratos": '27 cho',
            "proteina": '0 g',
            "calorias": '110 kcal',
            "calificacion": '4.8',
            "volumen_porcion_ml": '300',
            "disponibles_litros": '10',
            "meta_litros": '15',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 22,
            "raciones_meta": 50,
        },
        {
            "nombre": 'Hierba luisa',
            "imagen": 'comidas/img/bebidas/bebida3.jpg',
            "descripcion": 'Infusión de hierba luisa, servida caliente.',
            "precio": '4.00',
            "ingredientes": ['Agua', 'Hierba luisa'],
            "carbohidratos": '1 cho',
            "proteina": '0 g',
            "calorias": '5 kcal',
            "calificacion": '4.6',
            "volumen_porcion_ml": '250',
            "disponibles_litros": '6',
            "meta_litros": '10',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 18,
            "raciones_meta": 42,
        },
    ],

    "postre": [
        {
            "nombre": 'Arroz con leche',
            "imagen": 'comidas/img/postres/postre1.jpg',
            "descripcion": 'Arroz cremoso con leche, canela y anís.',
            "precio": '6.00',
            "ingredientes": ['Anís estrella', 'Arroz', 'Canela', 'Leche'],
            "carbohidratos": '42 cho',
            "proteina": '6 g',
            "calorias": '250 kcal',
            "calificacion": '4.9',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 20,
            "raciones_meta": 50,
        },
        {
            "nombre": 'Mazamorra morada',
            "imagen": 'comidas/img/postres/postre2.jpg',
            "descripcion": 'Mazamorra de maíz morado con canela y frutas secas.',
            "precio": '5.00',
            "ingredientes": ['Canela', 'Frutas secas', 'Maíz morado'],
            "carbohidratos": '55 cho',
            "proteina": '2 g',
            "calorias": '230 kcal',
            "calificacion": '4.8',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 25,
            "raciones_meta": 50,
        },
        {
            "nombre": 'Flan casero',
            "imagen": 'comidas/img/postres/postre3.jpg',
            "descripcion": 'Flan suave de huevo y leche con caramelo.',
            "precio": '6.00',
            "ingredientes": ['Azúcar', 'Caramelo', 'Huevo', 'Leche'],
            "carbohidratos": '38 cho',
            "proteina": '7 g',
            "calorias": '280 kcal',
            "calificacion": '4.7',
            
            "raciones": "Raciones: por confirmar",
            "platos_listos": 18,
            "raciones_meta": 42,
        },
    ]
}

NOMBRES_CATEGORIA = {
    "almuerzo": "Almuerzos",
    "ensalada": "Ensaladas",
    "sopa": "Sopas",
    "bebida": "Bebidas",
    "postre": "Postres",
}
CATEGORIA_SLUG = {
    "almuerzo": "almuerzos",
    "ensalada": "ensaladas",
    "sopa": "sopas",
    "bebida": "bebidas",
    "postre": "postres",
}
IMAGENES_CATEGORIA = {
    "almuerzo": ("almuerzos", "almuerzo", ".jpg"),
    "ensalada": ("ensaladas", "ensalada", ".jpg"),
    "sopa": ("sopas", "sopa", ".jpg"),
    "bebida": ("bebidas", "bebida", ".jpg"),
    "postre": ("postres", "postre", ".jpg"),
}
SECCIONES_INICIO = {
    "promociones": ("Promociones", "Aprovecha los favoritos de hoy", "promociones"),
    "cercanos": ("Cercanos a ti", "Opciones caseras para tu zona", "cercanos-para-ti"),
    "recomendaciones": ("Recomendaciones", "Los que más te pueden gustar", "recomendaciones"),
}

# Etiquetas editables para personalizar Recomendaciones según el perfil.
# "sin_lactosa" se basa en los ingredientes declarados en este menú de muestra.
ETIQUETAS_POR_PLATO = {
    "almuerzo-001": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-002": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-003": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-004": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-005": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-006": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-007": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-008": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-009": ["vegetariano", "sin_lactosa"],
    "almuerzo-010": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-011": ["vegetariano", "sin_lactosa"],
    "almuerzo-012": ["casero_tradicional"],
    "almuerzo-013": ["casero_tradicional"],
    "almuerzo-014": ["sin_lactosa", "alto_en_proteinas"],
    "almuerzo-015": ["vegetariano", "sin_lactosa"],
    "ensalada-001": ["sin_lactosa", "alto_en_proteinas"],
    "ensalada-002": ["vegetariano", "sin_lactosa"],
    "ensalada-003": ["vegetariano", "sin_lactosa"],
    "sopa-001": ["sin_lactosa", "alto_en_proteinas", "casero_tradicional"],
    "sopa-002": ["vegetariano", "sin_lactosa", "casero_tradicional"],
    "sopa-003": ["casero_tradicional"],
    "bebida-001": ["vegetariano", "sin_lactosa", "casero_tradicional"],
    "bebida-002": ["vegetariano", "sin_lactosa", "casero_tradicional"],
    "bebida-003": ["vegetariano", "sin_lactosa", "casero_tradicional"],
    "postre-001": ["vegetariano", "casero_tradicional"],
    "postre-002": ["vegetariano", "sin_lactosa", "casero_tradicional"],
    "postre-003": ["vegetariano", "casero_tradicional"],
}


def preparar_platos():
    """Prepara copias para las páginas; MENUS sigue siendo la fuente editable."""
    platos = []
    for categoria, elementos in MENUS.items():
        for indice, elemento in enumerate(elementos, start=1):
            plato = elemento.copy()
            plato.setdefault("slug", f"{categoria}-{indice:03d}")
            plato["etiquetas"] = list(ETIQUETAS_POR_PLATO.get(plato["slug"], []))
            plato.setdefault("categoria", CATEGORIA_SLUG.get(categoria, categoria))
            plato.setdefault("categoria_nombre", NOMBRES_CATEGORIA.get(categoria, categoria.title()))
            plato.setdefault("precio", "Por confirmar")
            plato.setdefault("calificacion", "4.8")
            plato.setdefault("ingredientes", ["Información por agregar"])
            if isinstance(plato["ingredientes"], str):
                plato["ingredientes"] = [parte.strip() for parte in plato["ingredientes"].split(",") if parte.strip()]
            plato.setdefault("calorias", "Por agregar")
            plato.setdefault("proteina", "Por agregar")
            plato.setdefault("carbohidratos", "Por agregar")

            # Si el archivo indicado aún no existe, usa la foto numerada de su categoría.
            ruta_relativa = plato.get("imagen", "")
            ruta_archivo = Path(__file__).parent / "static" / ruta_relativa
            if not ruta_relativa or not ruta_archivo.is_file():
                carpeta, prefijo, _ = IMAGENES_CATEGORIA.get(categoria, ("", "", ""))
                if categoria == "almuerzo":
                    carpeta_seccion = {
                        "promociones": "promociones",
                        "cercanos": "cercanos-para-ti",
                        "recomendaciones": "recomendaciones",
                    }.get(plato.get("seccion_inicio", ""), "promociones")
                    plato["imagen"] = f"comidas/img/{carpeta}/{carpeta_seccion}/{indice:03d}.jpg"
                else:
                    plato["imagen"] = f"comidas/img/{carpeta}/{prefijo}{indice}.jpg"

            try:
                meta = max(0, int(plato.get("raciones_meta", 0) or 0))
            except (TypeError, ValueError):
                meta = 0
            try:
                listos = max(0, int(plato.get("platos_listos", 0) or 0))
            except (TypeError, ValueError):
                listos = 0
            plato["platos_listos"] = listos
            plato["raciones_meta"] = meta
            plato["porcentaje_raciones"] = min(100, round(listos / meta * 100)) if meta else 0
            if "disponibles_litros" in plato:
                try:
                    litros_disponibles = max(0, float(plato["disponibles_litros"]))
                    meta_litros = max(0, float(plato.get("meta_litros", 0)))
                except (TypeError, ValueError):
                    litros_disponibles = meta_litros = 0
                plato["porcentaje_disponible"] = min(100, round(litros_disponibles / meta_litros * 100)) if meta_litros else 0
            platos.append(plato)
    return platos


def ordenar_con_cola(platos, indice):
    cola = ColaCircular()
    for plato in platos:
        cola.encolar(plato)
    for _ in range(indice % len(platos)):
        cola.encolar(cola.desencolar())
    return [cola.desencolar() for _ in range(len(platos))]


def inicio(request):
    platos = preparar_platos()
    perfil_usuario = (
        Perfil.objects.filter(usuario=request.user).only("preferencias_alimentarias").first()
        if request.user.is_authenticated else None
    )
    preferencias_usuario = set(perfil_usuario.preferencias_alimentarias or []) if perfil_usuario else set()
    almuerzos = [
        plato for plato in platos
        if plato["categoria"] == CATEGORIA_SLUG["almuerzo"]
    ]
    claves_seccion = list(SECCIONES_INICIO)
    grupos = {
        clave: almuerzos[posicion * 5:(posicion + 1) * 5]
        for posicion, clave in enumerate(claves_seccion)
    }
    if preferencias_usuario:
        grupos["recomendaciones"] = sorted(
            grupos["recomendaciones"],
            key=lambda plato: len(preferencias_usuario.intersection(plato["etiquetas"])),
            reverse=True,
        )

    colecciones = []
    for clave, (titulo, subtitulo, _) in SECCIONES_INICIO.items():
        if clave == "recomendaciones" and preferencias_usuario:
            subtitulo = "Priorizadas según tus preferencias alimentarias"
        total = len(grupos[clave])
        try:
            indice = int(request.GET.get(clave, 0)) % total if total else 0
        except (TypeError, ValueError):
            indice = 0
        colecciones.append({
            "clave": clave,
            "titulo": titulo,
            "subtitulo": subtitulo,
            "platos": ordenar_con_cola(grupos[clave], indice) if total else [],
        })
    return render(request, "comidas/inicio.html", {"colecciones": colecciones})


def explorar(request, categoria=None):
    platos = preparar_platos()
    consulta = request.GET.get("q", "").strip()
    categorias = []
    for clave, nombre in NOMBRES_CATEGORIA.items():
        elementos = [plato for plato in platos if plato["categoria"] == CATEGORIA_SLUG[clave]]
        carpeta, prefijo, _ = IMAGENES_CATEGORIA[clave]
        categorias.append({
            "slug": CATEGORIA_SLUG[clave],
            "nombre": nombre,
            "cantidad": len(elementos),
            "imagen": elementos[0]["imagen"] if elementos else f"comidas/img/{carpeta}/{prefijo}1.jpg",
            "nota": f"Platos preparados con cariño para disfrutar.",
        })

    if categoria:
        categoria_info = next((item for item in categorias if item["slug"] == categoria), None)
        if categoria_info is None:
            return render(request, "comidas/no_encontrado.html", status=404)
        visibles = [plato for plato in platos if plato["categoria"] == categoria]
        if consulta:
            visibles = [plato for plato in visibles if consulta.lower() in plato["nombre"].lower()]
        return render(request, "comidas/categoria.html", {
            "categoria": {**categoria_info, "nota": "Explora nuestros platos de esta categoría."},
            "platos": visibles,
            "consulta": consulta,
        })

    if consulta:
        visibles = [plato for plato in platos if consulta.lower() in plato["nombre"].lower() or consulta.lower() in plato["categoria_nombre"].lower()]
        return render(request, "comidas/resultados.html", {"consulta": consulta, "platos": visibles})
    return render(request, "comidas/explorar.html", {"categorias": categorias, "consulta": consulta})


def detalle_plato(request, slug):
    plato = next((item for item in preparar_platos() if item["slug"] == slug), None)
    if plato is None:
        return render(request, "comidas/no_encontrado.html", status=404)
    return render(request, "comidas/detalle.html", {"plato": plato})


def _limpiar_carrito_legacy_pendiente(request):
    # En la versión anterior el carrito enviado seguía en sesión junto al ID del recibo.
    if request.session.pop("nuba_pedido_pendiente", None) is not None:
        request.session["nuba_pedido"] = {}


def _pedidos_carrito_sesion(request):
    """Devuelve los pedidos aún no enviados al checkout, migrando el carrito antiguo."""
    pedidos = request.session.get("nuba_pedidos_carrito", [])
    if not isinstance(pedidos, list):
        pedidos = []

    carrito_antiguo = request.session.pop("nuba_pedido", {})
    if isinstance(carrito_antiguo, dict) and carrito_antiguo:
        pedidos.insert(0, {
            "id": uuid4().hex,
            "items": carrito_antiguo,
        })

    numeros_guardados = set(
        Pedido.objects.filter(usuario=request.user).values_list("numero_pedido", flat=True)
    ) if request.user.is_authenticated else set()
    numeros_actuales = []
    for grupo in pedidos:
        try:
            numero = int(grupo.get("numero", 0))
        except (TypeError, ValueError):
            numero = 0
        if numero > 0:
            numeros_actuales.append(numero)
    if not numeros_guardados:
        # Si se borró el historial (o aún no hay pedidos guardados), normaliza
        # también los borradores que ya estaban en la sesión, no solo los nuevos.
        for numero, grupo in enumerate(pedidos, start=1):
            grupo["numero"] = numero
            grupo.pop("numero_reservado", None)
            if not grupo.get("id"):
                grupo["id"] = uuid4().hex
        request.session["nuba_siguiente_numero_pedido"] = len(pedidos) + 1
        request.session["nuba_pedidos_carrito"] = pedidos
        return pedidos

    hay_conflicto = (
        len(numeros_actuales) != len(pedidos)
        or len(set(numeros_actuales)) != len(numeros_actuales)
        or any(numero in numeros_guardados for numero in numeros_actuales)
    )
    if hay_conflicto:
        # Conserva el orden de selección y da números consecutivos después del historial.
        siguiente_borrador = max(numeros_guardados, default=0) + 1
        for grupo in pedidos:
            grupo["numero"] = siguiente_borrador
            siguiente_borrador += 1

    usados = set()
    for grupo in pedidos:
        numero = int(grupo["numero"])
        grupo.pop("numero_reservado", None)
        usados.add(numero)
        if not grupo.get("id"):
            grupo["id"] = uuid4().hex

    request.session["nuba_siguiente_numero_pedido"] = max([*numeros_guardados, *usados], default=0) + 1
    request.session["nuba_pedidos_carrito"] = pedidos
    return pedidos


def _siguiente_numero_pedido(request, pedidos_sesion):
    numero_guardado = (
        Pedido.objects.filter(usuario=request.user).aggregate(ultimo=Max("numero_pedido"))["ultimo"] or 0
        if request.user.is_authenticated else 0
    )
    numeros_carrito = [int(grupo.get("numero", 0)) for grupo in pedidos_sesion]
    numero = max(
        numero_guardado + 1,
        max(numeros_carrito, default=0) + 1,
        1,
    )
    request.session["nuba_siguiente_numero_pedido"] = numero + 1
    return numero


def _guardar_pedidos_carrito(request, pedidos):
    request.session["nuba_pedidos_carrito"] = pedidos


def _detalle_pedidos_carrito(pedidos_sesion, por_slug):
    """Enriquece cada grupo de sesión con datos de catálogo y totales para las vistas."""
    pedidos = []
    for grupo in pedidos_sesion:
        items = []
        total = Decimal("0.00")
        for slug, cantidad_guardada in grupo.get("items", {}).items():
            plato = por_slug.get(slug)
            if not plato:
                continue
            try:
                cantidad = max(1, min(99, int(cantidad_guardada)))
                precio = Decimal(str(plato["precio"]))
            except (TypeError, ValueError, InvalidOperation):
                continue
            subtotal = precio * cantidad
            total += subtotal
            items.append({**plato, "cantidad": cantidad, "subtotal": subtotal})
        if items:
            pedidos.append({
                "id": grupo["id"],
                "numero": grupo["numero"],
                "items": items,
                "categorias": list(dict.fromkeys(item["categoria_nombre"] for item in items)),
                "total": total,
                "cantidad_total": sum(item["cantidad"] for item in items),
            })
    return pedidos


def _agrupar_items_por_categoria(pedido):
    grupos = {}
    for item in pedido.items.all():
        grupos.setdefault(item.categoria or "Otros", []).append(item)
    orden = list(NOMBRES_CATEGORIA.values())
    return [
        {"nombre": nombre, "items": items}
        for nombre, items in sorted(
            grupos.items(),
            key=lambda grupo: (orden.index(grupo[0]) if grupo[0] in orden else len(orden), grupo[0]),
        )
    ]


def pagina_pendiente(request, seccion):
    titulos = {"pedido": "Tu pedido", "perfil": "Tu perfil"}
    return render(request, "comidas/pendiente.html", {"titulo": titulos.get(seccion, "Próximamente")})


def pedido(request):
    """Cada envío del modal crea un pedido independiente en la sesión."""
    _limpiar_carrito_legacy_pendiente(request)

    catalogo = preparar_platos()
    por_slug = {plato["slug"]: plato for plato in catalogo}
    pedidos_sesion = _pedidos_carrito_sesion(request)

    if request.method == "POST":
        accion = request.POST.get("accion")
        slug = request.POST.get("slug", "")
        carrito_id = request.POST.get("carrito_id", "")

        if accion == "eliminar_historial":
            if request.user.is_authenticated:
                pedidos_guardados = Pedido.objects.filter(usuario=request.user)
                cantidad_eliminada = pedidos_guardados.count()
                pedidos_guardados.delete()
                for numero, pedido_nuevo in enumerate(pedidos_sesion, start=1):
                    pedido_nuevo["numero"] = numero
                    pedido_nuevo.pop("numero_reservado", None)
                request.session["nuba_siguiente_numero_pedido"] = len(pedidos_sesion) + 1
                _guardar_pedidos_carrito(request, pedidos_sesion)
                messages.success(request, f"Se eliminaron {cantidad_eliminada} pedidos guardados. Tus pedidos nuevos siguen en el carrito.")
            else:
                messages.info(request, "Inicia sesión para administrar tus pedidos guardados.")
            return redirect("pedido")

        if accion == "agregar":
            items_nuevo_pedido = {}
            for seleccionado in request.POST.getlist("platos"):
                if seleccionado not in por_slug:
                    continue
                try:
                    cantidad = int(request.POST.get(f"cantidad-{seleccionado}", "1"))
                except (TypeError, ValueError):
                    cantidad = 0
                if 1 <= cantidad <= 99:
                    items_nuevo_pedido[seleccionado] = cantidad
            if items_nuevo_pedido:
                pedidos_sesion.append({
                    "id": uuid4().hex,
                    "numero": _siguiente_numero_pedido(request, pedidos_sesion),
                    "items": items_nuevo_pedido,
                })
        elif accion in ("actualizar", "eliminar", "vaciar"):
            grupo = next((p for p in pedidos_sesion if p.get("id") == carrito_id), None)
            if grupo:
                if accion == "actualizar" and slug in por_slug:
                    try:
                        cantidad = int(request.POST.get("cantidad", "1"))
                    except (TypeError, ValueError):
                        cantidad = 0
                    if 1 <= cantidad <= 99:
                        grupo["items"][slug] = cantidad
                elif accion == "eliminar":
                    grupo["items"].pop(slug, None)
                    if not grupo["items"]:
                        pedidos_sesion.remove(grupo)
                elif accion == "vaciar":
                    pedidos_sesion.remove(grupo)

        _guardar_pedidos_carrito(request, pedidos_sesion)
        return redirect("pedido")

    pedidos_carrito = _detalle_pedidos_carrito(pedidos_sesion, por_slug)

    pedidos_guardados = list(
        Pedido.objects.filter(usuario=request.user).prefetch_related(
            Prefetch("items", queryset=ItemPedido.objects.order_by("id"))
        )
    ) if request.user.is_authenticated else []
    for pedido_guardado in pedidos_guardados:
        pedido_guardado.items_por_categoria = _agrupar_items_por_categoria(pedido_guardado)

    return render(request, "comidas/pedido.html", {
        "pedidos_carrito": pedidos_carrito,
        "pedidos_guardados": pedidos_guardados,
    })


COSTO_ENVIO = Decimal("8.00")  # Tarifa inicial editable según la zona de reparto.


@login_required(login_url="iniciar_sesion")
def checkout(request, carrito_id=None):
    _limpiar_carrito_legacy_pendiente(request)

    catalogo = preparar_platos()
    por_slug = {plato["slug"]: plato for plato in catalogo}
    pedidos_sesion = _pedidos_carrito_sesion(request)
    if carrito_id is None:
        if len(pedidos_sesion) == 1:
            return redirect("checkout_carrito", carrito_id=pedidos_sesion[0]["id"])
        messages.info(request, "Elige cuál de tus pedidos quieres continuar.")
        return redirect("pedido")
    grupo = next((p for p in pedidos_sesion if p.get("id") == carrito_id), None)
    if not grupo:
        messages.info(request, "Ese pedido ya no está en tu carrito. Revisa tus pedidos guardados.")
        return redirect("pedido")

    items = []
    subtotal = Decimal("0.00")

    for slug, cantidad_guardada in grupo.get("items", {}).items():
        plato = por_slug.get(slug)
        if not plato:
            continue
        try:
            cantidad = max(1, min(99, int(cantidad_guardada)))
            precio = Decimal(str(plato["precio"]))
        except (TypeError, ValueError, InvalidOperation):
            continue
        total_item = precio * cantidad
        subtotal += total_item
        items.append({**plato, "cantidad": cantidad, "subtotal": total_item})

    if not items:
        messages.info(request, "Agrega al menos un producto antes de continuar.")
        return redirect("pedido")

    cantidad_total = sum(item["cantidad"] for item in items)
    minutos_desde = 20 + (cantidad_total * 3)
    minutos_hasta = minutos_desde + 10
    formulario = CheckoutForm(
        request.POST if request.method == "POST" else None,
        usuario=request.user,
    )

    if request.method == "POST" and formulario.is_valid():
        datos = formulario.cleaned_data
        try:
            with transaction.atomic():
                # Serializa checkouts de la misma cuenta para evitar números repetidos.
                get_user_model().objects.select_for_update().get(pk=request.user.pk)
                pedido_creado = Pedido.objects.filter(
                    usuario=request.user,
                    clave_borrador=grupo["id"],
                ).first()

                if pedido_creado is None:
                    numeros_ocupados = set(
                        Pedido.objects.filter(usuario=request.user).values_list("numero_pedido", flat=True)
                    )
                    if grupo["numero"] in numeros_ocupados:
                        otros_borradores = [
                            int(otro.get("numero", 0))
                            for otro in pedidos_sesion
                            if otro is not grupo
                        ]
                        grupo["numero"] = max([*numeros_ocupados, *otros_borradores], default=0) + 1

                    if datos["usar_nueva_direccion"]:
                        direccion = Direccion.objects.create(
                            usuario=request.user,
                            tipo=datos["tipo_direccion_nueva"] or Direccion.Tipo.CASA,
                            direccion=datos["direccion_nueva"].strip(),
                            referencia=datos["referencia_nueva"].strip(),
                            es_predeterminada=not request.user.direcciones.exists(),
                        )
                    else:
                        direccion = datos["direccion_guardada"]

                    metodo_pago = datos["metodo_pago"]
                    pedido_creado = Pedido.objects.create(
                        usuario=request.user,
                        numero_pedido=grupo["numero"],
                        clave_borrador=grupo["id"],
                        direccion=direccion,
                        direccion_entrega=direccion.direccion,
                        referencia_entrega=direccion.referencia,
                        metodo_pago=metodo_pago,
                        estado=Pedido.Estado.RECIBIDO,
                        estado_pago=(
                            Pedido.EstadoPago.AL_RECIBIR
                            if metodo_pago == Pedido.MetodoPago.EFECTIVO
                            else Pedido.EstadoPago.PENDIENTE
                        ),
                        subtotal=subtotal,
                        costo_envio=COSTO_ENVIO,
                        total=subtotal + COSTO_ENVIO,
                        entrega_minutos_desde=minutos_desde,
                        entrega_minutos_hasta=minutos_hasta,
                    )
                    ItemPedido.objects.bulk_create([
                        ItemPedido(
                            pedido=pedido_creado,
                            plato_slug=item["slug"],
                            nombre_plato=item["nombre"],
                            categoria=item["categoria_nombre"],
                            imagen=item["imagen"],
                            precio_unitario=Decimal(str(item["precio"])),
                            cantidad=item["cantidad"],
                            subtotal=item["subtotal"],
                        )
                        for item in items
                    ])
        except IntegrityError:
            # Un reenvío simultáneo del mismo formulario recupera el recibo ya creado.
            pedido_creado = Pedido.objects.filter(
                usuario=request.user,
                clave_borrador=grupo["id"],
            ).first()
            if pedido_creado is None:
                raise

        # El recibo ya quedó guardado en la BD; el carrito se libera para un pedido nuevo.
        pedidos_sesion.remove(grupo)
        _guardar_pedidos_carrito(request, pedidos_sesion)
        metodo_pago = pedido_creado.metodo_pago
        if metodo_pago in (Pedido.MetodoPago.YAPE, Pedido.MetodoPago.PLIN):
            return redirect("pago_demo", pedido_id=pedido_creado.pk)
        return redirect("pedido_confirmado", pedido_id=pedido_creado.pk)

    return render(request, "comidas/checkout.html", {
        "form": formulario,
        "items": items,
        "numero_pedido_carrito": grupo["numero"],
        "subtotal": subtotal,
        "costo_envio": COSTO_ENVIO,
        "total": subtotal + COSTO_ENVIO,
        "cantidad_total": cantidad_total,
        "minutos_desde": minutos_desde,
        "minutos_hasta": minutos_hasta,
    })


@login_required(login_url="iniciar_sesion")
def pedido_confirmado(request, pedido_id):
    pedido_creado = get_object_or_404(
        Pedido.objects.prefetch_related(Prefetch("items", queryset=ItemPedido.objects.order_by("id"))),
        pk=pedido_id,
        usuario=request.user,
    )
    return render(request, "comidas/pedido_confirmado.html", {
        "pedido": pedido_creado,
        "items_por_categoria": _agrupar_items_por_categoria(pedido_creado),
    })


@login_required(login_url="iniciar_sesion")
def mis_pedidos(request):
    pedidos = Pedido.objects.prefetch_related(
        Prefetch("items", queryset=ItemPedido.objects.order_by("id"))
    ).filter(usuario=request.user)
    for pedido_creado in pedidos:
        pedido_creado.items_por_categoria = _agrupar_items_por_categoria(pedido_creado)
    return render(request, "comidas/mis_pedidos.html", {"pedidos": pedidos})


@login_required(login_url="iniciar_sesion")
def pago_demo(request, pedido_id):
    pedido_creado = get_object_or_404(Pedido, pk=pedido_id, usuario=request.user)
    if pedido_creado.metodo_pago == Pedido.MetodoPago.EFECTIVO:
        return redirect("pedido_confirmado", pedido_id=pedido_creado.pk)
    if pedido_creado.estado_pago == Pedido.EstadoPago.DEMO_APROBADO:
        return redirect("pedido_confirmado", pedido_id=pedido_creado.pk)

    intento_rechazado = pedido_creado.estado_pago == Pedido.EstadoPago.DEMO_RECHAZADO
    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "cambiar_metodo":
            nuevo_metodo = request.POST.get("metodo_pago")
            metodos_digitales = (Pedido.MetodoPago.YAPE, Pedido.MetodoPago.PLIN)
            if nuevo_metodo not in metodos_digitales:
                return JsonResponse({"ok": False, "error": "Elige Yape o Plin."}, status=400)
            pedido_creado.metodo_pago = nuevo_metodo
            update_fields = ["metodo_pago"]
            if pedido_creado.estado_pago == Pedido.EstadoPago.DEMO_RECHAZADO:
                pedido_creado.estado_pago = Pedido.EstadoPago.PENDIENTE
                update_fields.append("estado_pago")
                intento_rechazado = False
            pedido_creado.save(update_fields=update_fields)
            metodo_label = pedido_creado.get_metodo_pago_display()
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return JsonResponse({"ok": True, "metodo": nuevo_metodo, "metodo_label": metodo_label})
            return redirect("pago_demo", pedido_id=pedido_creado.pk)
        if accion == "simular_aprobado":
            pedido_creado.estado_pago = Pedido.EstadoPago.DEMO_APROBADO
            pedido_creado.estado = Pedido.Estado.PREPARANDO
            pedido_creado.save(update_fields=("estado_pago", "estado"))
            return redirect("pedido_confirmado", pedido_id=pedido_creado.pk)
        if accion == "simular_rechazado":
            pedido_creado.estado_pago = Pedido.EstadoPago.DEMO_RECHAZADO
            pedido_creado.save(update_fields=("estado_pago",))
            return redirect("pago_demo", pedido_id=pedido_creado.pk)

    token_qr = signing.dumps(
        {"pedido_id": pedido_creado.pk, "user_id": request.user.pk},
        salt="comidas.pago-demo.qr",
    )
    url_qr = request.build_absolute_uri(reverse("pago_demo_qr", args=[token_qr]))
    qr_svg = mark_safe(qrcode.make(url_qr, image_factory=SvgPathImage).to_string(encoding="unicode"))

    # La plantilla con avisos se conserva como alternativa.
    return render(request, "comidas/pago_demo_sin_avisos.html", {
        "pedido": pedido_creado,
        "intento_rechazado": intento_rechazado,
        "qr_svg": qr_svg,
        "qr_url": url_qr,
        "estado_url": reverse("pago_demo_estado", args=[token_qr]),
    })


def pago_demo_qr(request, token):
    pedido_creado = _pedido_desde_token_pago(token)
    if pedido_creado.metodo_pago == Pedido.MetodoPago.EFECTIVO:
        raise Http404("Este pedido no usa pago digital.")

    if not request.user.is_authenticated:
        # La sugerencia se guarda en la sesión del móvil, no en la URL.
        request.session["qr_login_username"] = pedido_creado.usuario.get_username()
        destino_pago = reverse("pago_demo_qr", args=[token])
        destino_login = f"{reverse('iniciar_sesion')}?{urlencode({'next': destino_pago})}"
        return redirect(destino_login)

    # El enlace de pago queda vinculado a la cuenta que creó el pedido.
    if request.user.pk != pedido_creado.usuario_id:
        raise Http404("Este enlace de pago pertenece a otra cuenta.")

    if request.method == "POST" and pedido_creado.estado_pago != Pedido.EstadoPago.DEMO_APROBADO:
        pedido_creado.estado_pago = Pedido.EstadoPago.DEMO_APROBADO
        pedido_creado.estado = Pedido.Estado.PREPARANDO
        pedido_creado.save(update_fields=("estado_pago", "estado"))

    return render(request, "comidas/pago_demo_qr.html", {
        "pedido": pedido_creado,
        "aprobado": pedido_creado.estado_pago == Pedido.EstadoPago.DEMO_APROBADO,
    })


def pago_demo_estado(request, token):
    pedido_creado = _pedido_desde_token_pago(token)
    if pedido_creado.metodo_pago == Pedido.MetodoPago.EFECTIVO:
        raise Http404("Este pedido no usa pago digital.")
    return JsonResponse({
        "estado": pedido_creado.estado_pago,
        "aprobado": pedido_creado.estado_pago == Pedido.EstadoPago.DEMO_APROBADO,
        "confirmacion_url": reverse("pedido_confirmado", args=[pedido_creado.pk]),
    })




INVENTARIO = [
    {
        "id": "arroz",
        "nombre": "Arroz",
        "categoria": "Granos",
        "cantidad": 120,
        "unidad": "kg",
        "minimo": 40,
        "capacidad": 150,
        "lote": "#001",
        "imagen": "comidas/img/inventario/001.jpg",
    },
    {
        "id": "papa",
        "nombre": "Papa blanca",
        "categoria": "Tubérculos",
        "cantidad": 500,
        "unidad": "kg",
        "minimo": 150,
        "capacidad": 600,
        "lote": "#002",
        "imagen": "comidas/img/inventario/002.jpg",
    },
    {
        "id": "cebolla",
        "nombre": "Cebolla roja",
        "categoria": "Verduras",
        "cantidad": 35,
        "unidad": "kg",
        "minimo": 50,
        "capacidad": 100,
        "lote": "#003",
        "imagen": "comidas/img/inventario/003.jpg",
    },
    {
        "id": "aceite",
        "nombre": "Aceite vegetal",
        "categoria": "Abarrotes",
        "cantidad": 18,
        "unidad": "L",
        "minimo": 8,
        "capacidad": 24,
        "lote": "#004",
        "imagen": "comidas/img/inventario/004.jpg",
    },
]


def inventario(request):
    categorias = ["Todos", "Granos", "Tubérculos", "Verduras", "Abarrotes"]

    # El POST ocurre cuando se confirma un ajuste en la ventana.
    if request.method == "POST":
        if request.POST.get("accion") == "limpiar_historial":
            request.session["inventario_movimientos"] = []
            return redirect("inventario")

        producto_id = request.POST.get("producto_id")
        accion = request.POST.get("accion")

        try:
            delta = int(request.POST.get("delta", "0"))
        except (TypeError, ValueError):
            delta = 0

        producto_base = next(
            (p for p in INVENTARIO if p["id"] == producto_id),
            None,
        )

        if producto_base and delta != 0 and accion == "ajustar":
            stock = request.session.get("inventario_stock", {})
            clave = producto_base["id"]

            cantidad_anterior = stock.get(clave, producto_base["cantidad"])
            cantidad_nueva = cantidad_anterior + delta

            # El stock no puede ser negativo.
            if cantidad_nueva >= 0:
                stock[clave] = cantidad_nueva
                request.session["inventario_stock"] = stock

                movimiento_nuevo = {
                    "producto": producto_base["nombre"],
                    "categoria": producto_base["categoria"],
                    "lote": producto_base["lote"],
                    "unidad": producto_base["unidad"],
                    "delta": delta,
                    "cambio": f"+{delta}" if delta > 0 else str(delta),
                    "tipo": "aumento" if delta > 0 else "disminucion",
                    "anterior": cantidad_anterior,
                    "nuevo": cantidad_nueva,
                    "fecha": timezone.localtime().strftime("%d/%m/%Y %H:%M"),
                }

                # Reconstruye la pila desde la sesión.
                # La sesión guarda una lista simple porque Django
                # no puede guardar directamente los nodos de Python.
                guardados = request.session.get("inventario_movimientos", [])
                pila = Pila()

                # Se guardan del más nuevo al más antiguo.
                # Para reconstruir la pila, se insertan al revés.
                for movimiento in reversed(guardados):
                    pila.push(movimiento)

                # El movimiento recién confirmado queda en la cima.
                pila.push(movimiento_nuevo)

                # pop() produce el orden LIFO: nuevo primero.
                historial = []
                while not pila.is_empty():
                    historial.append(pila.pop())

                request.session["inventario_movimientos"] = historial

        return redirect("inventario")

    stock_guardado = request.session.get("inventario_stock", {})
    todos_los_productos = []

    for producto_base in INVENTARIO:
        producto = producto_base.copy()
        producto["cantidad"] = stock_guardado.get(
            producto["id"],
            producto_base["cantidad"],
        )
        producto["critico"] = producto["cantidad"] <= producto["minimo"]
        producto["porcentaje"] = min(
            100,
            round(producto["cantidad"] / producto["capacidad"] * 100),
        )
        todos_los_productos.append(producto)

    categoria = request.GET.get("categoria", "Todos")
    if categoria not in categorias:
        categoria = "Todos"

    busqueda = request.GET.get("q", "").strip().lower()
    productos_visibles = todos_los_productos

    if categoria != "Todos":
        productos_visibles = [
            p for p in productos_visibles
            if p["categoria"] == categoria
        ]

    if busqueda:
        productos_visibles = [
            p for p in productos_visibles
            if busqueda in p["nombre"].lower()
        ]

    total_criticos = sum(
        1 for p in todos_los_productos if p["critico"]
    )

    historial_completo = request.session.get("inventario_movimientos", [])
    movimientos_por_pagina = 5
    total_paginas = max(
        1,
        (len(historial_completo) + movimientos_por_pagina - 1)
        // movimientos_por_pagina
    )

    try:
        pagina_actual = int(request.GET.get("pagina", 1))
    except ValueError:
        pagina_actual = 1

    pagina_actual = max(1, min(pagina_actual, total_paginas))

    inicio = (pagina_actual - 1) * movimientos_por_pagina
    movimientos_pagina = historial_completo[
        inicio:inicio + movimientos_por_pagina
    ]

    return render(request, "comidas/inventario.html", {
        "productos": productos_visibles,
        "categorias": categorias,
        "categoria_actual": categoria,
        "busqueda": request.GET.get("q", ""),
        "total_insumos": len(todos_los_productos),
        "total_criticos": total_criticos,
        "movimientos": movimientos_pagina,
        "pagina_actual": pagina_actual,
        "total_paginas": total_paginas,
        "pagina_anterior": max(1, pagina_actual - 1),
        "pagina_siguiente": min(total_paginas, pagina_actual + 1),
    })


def registro(request):
    if request.user.is_authenticated:
        return redirect("perfil")

    datos = request.POST if request.method == "POST" else None
    form = RegistroForm(datos)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]
        user_model = get_user_model()
        with transaction.atomic():
            usuario = user_model.objects.create_user(
                username=form.cleaned_data["username"],
                email=email,
                password=form.cleaned_data["password1"],
            )
            Perfil.objects.create(
                usuario=usuario,
                nombre_completo=form.cleaned_data["nombre_completo"],
                celular=form.cleaned_data["celular"],
            )
            Direccion.objects.create(
                usuario=usuario,
                tipo=Direccion.Tipo.CASA,
                direccion=form.cleaned_data["direccion"],
                es_predeterminada=True,
            )
        login(request, usuario)
        messages.success(request, "Tu cuenta está lista. ¡Bienvenido a Nuba!")
        return redirect("perfil")

    return render(request, "comidas/registro.html", {"form": form})


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect("perfil")

    datos = request.POST if request.method == "POST" else None
    usuario_sugerido = request.session.pop("qr_login_username", "") if request.method == "GET" else ""
    iniciales = {"username": usuario_sugerido} if usuario_sugerido else None
    form = InicioSesionForm(request, data=datos, initial=iniciales)
    form.fields["username"].label = "Nombre de usuario o correo electrónico"
    form.fields["username"].widget.attrs.update({
        "autocomplete": "username",
        "autocapitalize": "none",
        "spellcheck": "false",
        "placeholder": "Tu usuario o correo",
    })
    form.fields["password"].label = "Contraseña"
    form.fields["password"].widget.attrs.update({"autocomplete": "current-password"})

    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        messages.success(request, "Has iniciado sesión.")
        siguiente = request.POST.get("next") or request.GET.get("next", "")
        if url_has_allowed_host_and_scheme(
            url=siguiente,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(siguiente)
        return redirect("perfil")

    siguiente = request.POST.get("next") or request.GET.get("next", "")
    return render(request, "comidas/iniciar_sesion.html", {
        "form": form,
        "next": siguiente,
        "es_pago_qr": siguiente.startswith("/pedido/pago-demo/qr/"),
    })


@login_required(login_url="iniciar_sesion")
def perfil(request):
    perfil_usuario, _ = Perfil.objects.get_or_create(usuario=request.user)
    direcciones = request.user.direcciones.all()
    perfil_form = PerfilForm(instance=perfil_usuario)
    direccion_form = DireccionForm()

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "actualizar_perfil":
            perfil_form = PerfilForm(request.POST, instance=perfil_usuario)
            if perfil_form.is_valid():
                perfil_form.save()
                messages.success(request, "Tus datos y preferencias se actualizaron.")
                return redirect("perfil")
        elif accion == "agregar_direccion":
            direccion_form = DireccionForm(request.POST)
            if direccion_form.is_valid():
                direccion = direccion_form.save(commit=False)
                direccion.usuario = request.user
                if direccion.es_predeterminada or not direcciones.exists():
                    Direccion.objects.filter(usuario=request.user).update(es_predeterminada=False)
                    direccion.es_predeterminada = True
                direccion.save()
                messages.success(request, "La dirección se guardó.")
                return redirect("perfil")
        elif accion == "marcar_direccion":
            direccion = get_object_or_404(
                Direccion,
                pk=request.POST.get("direccion_id"),
                usuario=request.user,
            )
            Direccion.objects.filter(usuario=request.user).update(es_predeterminada=False)
            direccion.es_predeterminada = True
            direccion.save(update_fields=("es_predeterminada", "actualizada"))
            messages.success(request, "Se actualizó tu dirección principal.")
            return redirect("perfil")
        elif accion == "eliminar_direccion":
            direccion = get_object_or_404(
                Direccion,
                pk=request.POST.get("direccion_id"),
                usuario=request.user,
            )
            era_predeterminada = direccion.es_predeterminada
            direccion.delete()
            if era_predeterminada:
                nueva_predeterminada = request.user.direcciones.first()
                if nueva_predeterminada:
                    nueva_predeterminada.es_predeterminada = True
                    nueva_predeterminada.save(update_fields=("es_predeterminada", "actualizada"))
            messages.success(request, "La dirección se eliminó.")
            return redirect("perfil")

    return render(request, "comidas/perfil.html", {
        "perfil_form": perfil_form,
        "direccion_form": direccion_form,
        "direcciones": direcciones,
    })


@login_required(login_url="iniciar_sesion")
def cerrar_sesion(request):
    if request.method == "POST":
        logout(request)
        messages.success(request, "Has cerrado sesión.")
    return redirect("iniciar_sesion")


@require_POST
def toggle_favorito(request):
    if not request.user.is_authenticated:
        return JsonResponse({"login_url": reverse("iniciar_sesion")}, status=401)

    slug = request.POST.get("slug", "").strip()
    if not any(plato["slug"] == slug for plato in preparar_platos()):
        return JsonResponse({"error": "No encontramos ese plato."}, status=404)

    favorito = Favorito.objects.filter(usuario=request.user, plato_slug=slug).first()
    if favorito:
        favorito.delete()
        esta_guardado = False
    else:
        Favorito.objects.get_or_create(usuario=request.user, plato_slug=slug)
        esta_guardado = True

    cantidad = Favorito.objects.filter(usuario=request.user).count()
    return JsonResponse({"favorito": esta_guardado, "cantidad": cantidad})


@login_required(login_url="iniciar_sesion")
def favoritos(request):
    # La pila reordena los registros del más antiguo al más nuevo:
    # al desapilar, el favorito agregado más recientemente aparece primero.
    pila = Pila()
    for favorito in Favorito.objects.filter(usuario=request.user).order_by("creado", "id"):
        pila.push({"slug": favorito.plato_slug, "creado": favorito.creado})

    catalogo = {plato["slug"]: plato for plato in preparar_platos()}
    platos_favoritos = []
    while not pila.is_empty():
        guardado = pila.pop()
        plato = catalogo.get(guardado["slug"])
        if plato:
            plato = plato.copy()
            plato["favorito_desde"] = guardado["creado"]
            platos_favoritos.append(plato)

    categorias = [
        {"slug": slug, "nombre": NOMBRES_CATEGORIA[categoria]}
        for categoria, slug in CATEGORIA_SLUG.items()
    ]
    categoria_actual = request.GET.get("categoria", "todos")
    slugs_validos = {categoria["slug"] for categoria in categorias}
    if categoria_actual not in slugs_validos and categoria_actual != "todos":
        categoria_actual = "todos"

    if categoria_actual != "todos":
        platos_favoritos = [
            plato for plato in platos_favoritos
            if plato["categoria"] == categoria_actual
        ]

    return render(request, "comidas/favoritos.html", {
        "platos": platos_favoritos,
        "categorias": categorias,
        "categoria_actual": categoria_actual,
        "total_favoritos": Favorito.objects.filter(usuario=request.user).count(),
    })

