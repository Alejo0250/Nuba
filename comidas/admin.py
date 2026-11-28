from django.contrib import admin
from .models import Direccion, Favorito, ItemPedido, Pedido, Perfil


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("nombre_completo", "usuario", "celular", "actualizado")
    search_fields = ("nombre_completo", "usuario__username", "usuario__email", "celular")


@admin.register(Direccion)
class DireccionAdmin(admin.ModelAdmin):
    list_display = ("direccion", "usuario", "tipo", "es_predeterminada", "actualizada")
    list_filter = ("tipo", "es_predeterminada")
    search_fields = ("direccion", "referencia", "usuario__username", "usuario__email")


@admin.register(Favorito)
class FavoritoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "plato_slug", "creado")
    list_filter = ("creado",)
    search_fields = ("usuario__username", "usuario__email", "plato_slug")


class ItemPedidoInline(admin.TabularInline):
    model = ItemPedido
    extra = 0
    readonly_fields = ("plato_slug", "nombre_plato", "categoria", "imagen", "precio_unitario", "cantidad", "subtotal")


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ("id", "usuario", "estado", "metodo_pago", "estado_pago", "total", "creado")
    list_filter = ("estado", "metodo_pago", "estado_pago", "creado")
    search_fields = ("usuario__username", "usuario__email", "direccion_entrega")
    readonly_fields = ("usuario", "direccion", "direccion_entrega", "referencia_entrega", "metodo_pago", "subtotal", "costo_envio", "total", "entrega_minutos_desde", "entrega_minutos_hasta", "creado")
    inlines = (ItemPedidoInline,)
