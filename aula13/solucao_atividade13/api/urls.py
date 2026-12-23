from django.urls import include, path
from django.utils.csp import CSP
from django.views.decorators.csp import csp_override
from rest_framework import routers

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
)

from . import views



CDN = "https://cdn.jsdelivr.net"
CSP_DOCS = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF, CDN, CSP.UNSAFE_INLINE],
    "style-src": [CSP.SELF, CDN, CSP.UNSAFE_INLINE],
    "img-src": [CSP.SELF, CDN, "data:"],
}

router = routers.DefaultRouter()

router.register(
    "produtos",
    views.ProdutoViewSet,
    basename="produto"
)

router.register(
    "pedidos",
    views.PedidoViewSet
)

router.register(
    "produtores",
    views.ProdutorViewSet,
    basename="produtor"
)

router.register(
    "pontos-retirada",
    views.PontoRetiradaViewSet,
    basename="ponto-retirada"
)


router.register(
    "painel/produtos",
    views.PainelProdutoViewSet,
    basename="painel-produto",
)

router.register(
    "painel/pedidos",
    views.PainelPedidoViewSet,
    basename="painel-pedido",
)

urlpatterns = [
    path("", include(router.urls)),
    path("token/", views.ObterToken.as_view(), name="token"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "docs/",
        csp_override(CSP_DOCS)(SpectacularSwaggerView.as_view(url_name="schema")),
        name="docs"
    ),
]

