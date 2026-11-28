from django.conf import settings
from django.db import models


class Perfil(models.Model):
    """Datos personales y preferencias asociadas a una cuenta de Django."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
    )
    nombre_completo = models.CharField(max_length=150, blank=True)
    celular = models.CharField(max_length=20, blank=True)
    preferencias_alimentarias = models.JSONField(default=list, blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "perfil"
        verbose_name_plural = "perfiles"
        ordering = ["usuario__username"]

    def __str__(self):
        return self.nombre_completo or self.usuario.get_username()


class Direccion(models.Model):
    class Tipo(models.TextChoices):
        CASA = "casa", "Casa"
        TRABAJO = "trabajo", "Trabajo"
        OTRA = "otra", "Otra dirección"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="direcciones",
    )
    tipo = models.CharField(max_length=12, choices=Tipo.choices, default=Tipo.CASA)
    direccion = models.CharField(max_length=255)
    referencia = models.CharField(max_length=255, blank=True)
    es_predeterminada = models.BooleanField(default=False)
    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "dirección"
        verbose_name_plural = "direcciones"
        ordering = ["-es_predeterminada", "-creada"]

    def __str__(self):
        return f"{self.get_tipo_display()}: {self.direccion}"


class Favorito(models.Model):
    """Un plato guardado por una cuenta; el catálogo sigue viviendo en MENUS."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favoritos",
    )
    plato_slug = models.CharField(max_length=120)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "favorito"
        verbose_name_plural = "favoritos"
        ordering = ["-creado", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=("usuario", "plato_slug"),
                name="favorito_unico_por_usuario_y_plato",
            ),
        ]

    def __str__(self):
        return f"{self.usuario.get_username()} · {self.plato_slug}"


class Pedido(models.Model):
    class MetodoPago(models.TextChoices):
        YAPE = "yape", "Yape"
        PLIN = "plin", "Plin"
        EFECTIVO = "efectivo", "Efectivo al recibir"

    class Estado(models.TextChoices):
        RECIBIDO = "recibido", "Recibido"
        PREPARANDO = "preparando", "Preparando"
        EN_CAMINO = "en_camino", "En camino"
        ENTREGADO = "entregado", "Entregado"
        CANCELADO = "cancelado", "Cancelado"

    class EstadoPago(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente de verificar"
        AL_RECIBIR = "al_recibir", "Pago al recibir"
        DEMO_APROBADO = "demo_aprobado", "Aprobado (simulación)"
        DEMO_RECHAZADO = "demo_rechazado", "Rechazado (simulación)"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pedidos_nuba",
    )
    numero_pedido = models.PositiveIntegerField()
    clave_borrador = models.CharField(max_length=32, unique=True, null=True, blank=True)
    direccion = models.ForeignKey(
        "Direccion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pedidos",
    )
    direccion_entrega = models.CharField(max_length=255)
    referencia_entrega = models.CharField(max_length=255, blank=True)
    metodo_pago = models.CharField(max_length=12, choices=MetodoPago.choices)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.RECIBIDO)
    estado_pago = models.CharField(max_length=20, choices=EstadoPago.choices, default=EstadoPago.PENDIENTE)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    costo_envio = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    entrega_minutos_desde = models.PositiveSmallIntegerField(default=25)
    entrega_minutos_hasta = models.PositiveSmallIntegerField(default=35)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado", "-id"]
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"
        constraints = [
            models.UniqueConstraint(
                fields=("usuario", "numero_pedido"),
                name="pedido_numero_usuario_unico",
            ),
        ]

    def __str__(self):
        return f"Pedido #{self.numero_pedido} · {self.usuario.get_username()}"


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="items")
    plato_slug = models.CharField(max_length=120)
    nombre_plato = models.CharField(max_length=150)
    categoria = models.CharField(max_length=60)
    imagen = models.CharField(max_length=255, blank=True)
    precio_unitario = models.DecimalField(max_digits=8, decimal_places=2)
    cantidad = models.PositiveSmallIntegerField()
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "producto del pedido"
        verbose_name_plural = "productos del pedido"

    def __str__(self):
        return f"{self.cantidad} × {self.nombre_plato} (pedido #{self.pedido_id})"
