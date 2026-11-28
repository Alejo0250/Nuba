from django.urls import path

from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("explorar/", views.explorar, name="explorar"),
    path("explorar/<slug:categoria>/", views.explorar, name="explorar_categoria"),
    path("plato/<slug:slug>/", views.detalle_plato, name="detalle_plato"),
    path("pedido/", views.pedido, name="pedido"),
    path("pedido/mis-pedidos/", views.mis_pedidos, name="mis_pedidos"),
    path("pedido/checkout/", views.checkout, name="checkout"),
    path("pedido/checkout/<str:carrito_id>/", views.checkout, name="checkout_carrito"),
    path("pedido/<int:pedido_id>/pago-demo/", views.pago_demo, name="pago_demo"),
    path("pedido/pago-demo/qr/<str:token>/", views.pago_demo_qr, name="pago_demo_qr"),
    path("pedido/pago-demo/estado/<str:token>/", views.pago_demo_estado, name="pago_demo_estado"),
    path("pedido/confirmado/<int:pedido_id>/", views.pedido_confirmado, name="pedido_confirmado"),
    path("cuenta/registro/", views.registro, name="registro"),
    path("cuenta/iniciar-sesion/", views.iniciar_sesion, name="iniciar_sesion"),
    path("cuenta/cerrar-sesion/", views.cerrar_sesion, name="cerrar_sesion"),
    path("perfil/", views.perfil, name="perfil"),
    path("favoritos/", views.favoritos, name="favoritos"),
    path("favoritos/cambiar/", views.toggle_favorito, name="toggle_favorito"),
    path("inventario/", views.inventario, name="inventario"),
]
