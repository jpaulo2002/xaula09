from rest_framework.permissions import IsAuthenticated
from django.utils import timezone

from rest_framework import filters, mixins, viewsets
from rest_framework.exceptions import ValidationError
from drf_spectacular.utils import (
    OpenApiParameter, OpenApiTypes, extend_schema, extend_schema_view,
)

from catalogo.models import Produto, Produtor
from pedidos.models import ItemPedido, Pedido, PontoRetirada
from django.db.models import Prefetch

from . import serializers
from .permissions import EhDonoDoProduto, EhProdutor


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter(
                "categoria", OpenApiTypes.STR, OpenApiParameter.QUERY,
                description="Slug da categoria para filtrar os produtos.",
            ),
            OpenApiParameter(
                "mes", OpenApiTypes.INT, OpenApiParameter.QUERY,
                description="Mês de 1 a 12 para filtrar pela disponibilidade da safra.",
            ),
        ]
    )
)
class ProdutoViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = serializers.ProdutoSerializer
    lookup_field = "slug"

    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    search_fields = [
        "nome", "variedade", "produtor__nome"
    ]
    ordering_fields = [
        "nome", "preco_centavos"
    ]

    def get_queryset(self):
        produtos = Produto.objects.select_related(
            "categoria", "unidade", "produtor"
        ).prefetch_related("safras")

        categoria = self.request.query_params.get("categoria")

        if categoria:
            produtos = produtos.filter(
                categoria__slug=categoria
            )

        mes = self.request.query_params.get("mes")

        if mes:
            if mes not in [str(n) for n in range(1, 13)]:
                raise ValidationError({
                    "mes": "Use um número de 1 a 12."
                })

            produtos = produtos.disponiveis_em(int(mes))

        return produtos

    def get_serializer_context(self):
        contexto = super().get_serializer_context()
        mes = timezone.localdate().month

        contexto["disponiveis"] = set(
            Produto.objects.disponiveis_em(mes).values_list(
                "pk", flat=True
            )
        )

        return contexto


class PedidoViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Pedido.objects.prefetch_related("itens")
    serializer_class = serializers.PedidoSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "codigo"


class ProdutorViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Produtor.objects.all()
    lookup_field = "slug"

    def get_queryset(self):
        produtores = Produtor.objects.all()

        if self.action == "retrieve":
            produtores = produtores.prefetch_related(
                Prefetch(
                    "produtos",
                    queryset=Produto.objects.select_related(
                        "unidade"
                    ).order_by("nome")
                )
            )

        return produtores

    def get_serializer_class(self):
        if self.action == "retrieve":
            return serializers.ProdutorDetalheSerializer

        return serializers.ProdutorListaSerializer


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter(
                "produtor", OpenApiTypes.STR, OpenApiParameter.QUERY,
                description="Slug do produtor; retorna somente pontos associados a ele.",
            ),
        ]
    )
)
class PontoRetiradaViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = serializers.PontoRetiradaSerializer
    queryset = PontoRetirada.objects.all()

    def get_queryset(self):
        pontos = PontoRetirada.objects.prefetch_related(
            "produtores"
        )

        produtor = self.request.query_params.get("produtor")

        if produtor:
            pontos = pontos.filter(
                produtores__slug=produtor
            ).distinct()

        return pontos


# Emissão de tokens com limite de tentativas por minuto.
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.throttling import ScopedRateThrottle


class ObterToken(ObtainAuthToken):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token"


class PainelProdutoViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = serializers.PainelProdutoSerializer
    permission_classes = [IsAuthenticated, EhProdutor, EhDonoDoProduto]
    lookup_field = "slug"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Produto.objects.none()

        produtos = Produto.objects.select_related("unidade", "produtor")

        if self.action == "list":
            produtos = produtos.filter(produtor__usuario=self.request.user)

        return produtos



class PainelPedidoViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = serializers.PedidoProdutorSerializer
    permission_classes = [IsAuthenticated, EhProdutor]
    lookup_field = "codigo"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Pedido.objects.none()

        itens_do_produtor = (
            ItemPedido.objects
            .filter(produto__produtor__usuario=self.request.user)
            .select_related("produto")
        )

        return (
            Pedido.objects
            .filter(itens__produto__produtor__usuario=self.request.user)
            .select_related("ponto_retirada")
            .prefetch_related(
                Prefetch(
                    "itens",
                    queryset=itens_do_produtor,
                    to_attr="itens_do_produtor",
                )
            )
            .distinct()
            .order_by("-criado_em")
        )
