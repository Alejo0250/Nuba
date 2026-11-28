def menu_catalogo(request):
    """Hace el catálogo disponible para el selector de pedido en todas las páginas."""
    from .views import preparar_platos

    favoritos_slugs = []
    if request.user.is_authenticated:
        from .models import Favorito

        favoritos_slugs = list(
            Favorito.objects.filter(usuario=request.user).values_list("plato_slug", flat=True)
        )

    return {
        "catalogo_pedido": preparar_platos(),
        "favoritos_slugs": favoritos_slugs,
    }
