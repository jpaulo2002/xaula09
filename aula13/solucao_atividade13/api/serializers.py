from django.core.exceptions import ValidationError as ErroDoDjango
from rest_framework import serializers

from catalogo.models import JanelaSafra, Produto, Produtor, Unidade
from pedidos.models import ItemPedido, Pedido, PontoRetirada
from pedidos.servicos import criar_pedido


class UnidadeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unidade
        fields = ["nome", "sigla", "fracionavel"]


class ProdutorResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Produtor
        fields = ["nome", "slug", "comunidade"]


class JanelaSafraSerializer(serializers.ModelSerializer):
    class Meta:
        model = JanelaSafra
        fields = ["mes_inicio", "mes_fim", "situacao"]


class ProdutoSerializer(serializers.ModelSerializer):
    categoria = serializers.SlugRelatedField(
        slug_field="slug", read_only=True
    )
    unidade = UnidadeSerializer(read_only=True)
    produtor = ProdutorResumoSerializer(read_only=True)
    safras = JanelaSafraSerializer(many=True, read_only=True)
    disponivel_agora = serializers.SerializerMethodField()

    class Meta:
        model = Produto
        fields = [
            "slug", "nome", "variedade", "categoria",
            "preco_centavos", "estoque", "unidade",
            "produtor", "safras", "disponivel_agora",
        ]

    def get_disponivel_agora(self, produto) -> bool:
        return produto.pk in self.context["disponiveis"]


class ItemEntradaSerializer(serializers.Serializer):
    produto = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Produto.objects.all()
    )
    quantidade = serializers.DecimalField(
        max_digits=8, decimal_places=3
    )


class ItemSaidaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemPedido
        fields = [
            "nome_produto",
            "nome_unidade",
            "preco_unitario_centavos",
            "quantidade",
        ]


class PedidoSerializer(serializers.ModelSerializer):
    itens = ItemEntradaSerializer(many=True, write_only=True)
    itens_do_pedido = ItemSaidaSerializer(
        source="itens", many=True, read_only=True
    )

    class Meta:
        model = Pedido
        fields = [
            "codigo", "comprador", "telefone", "email", "ponto_retirada",
            "situacao", "criado_em", "itens", "itens_do_pedido",
        ]
        read_only_fields = ["codigo", "situacao", "criado_em"]
        extra_kwargs = {
            "telefone": {"write_only": True},
            "email": {"write_only": True},
        }

    def validate_itens(self, itens):
        if not itens:
            raise serializers.ValidationError(
                "O pedido precisa de pelo menos um item."
            )

        slugs = [item["produto"].slug for item in itens]

        if len(slugs) != len(set(slugs)):
            raise serializers.ValidationError(
                "Cada produto aparece uma vez só."
            )

        return itens

    def create(self, dados):
        carrinho = {
            str(item["produto"].pk): str(item["quantidade"])
            for item in dados["itens"]
        }

        try:
            return criar_pedido(carrinho, dados)
        except ErroDoDjango as erro:
            raise serializers.ValidationError(
                {"itens": erro.messages}
            )


class ProdutoDoProdutorSerializer(serializers.ModelSerializer):
    unidade = serializers.SlugRelatedField(
        slug_field="sigla", read_only=True
    )

    class Meta:
        model = Produto
        fields = [
            "slug", "nome", "preco_centavos", "unidade"
        ]


class ProdutorListaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Produtor
        fields = ["nome", "slug", "comunidade"]


class ProdutorDetalheSerializer(serializers.ModelSerializer):
    produtos = ProdutoDoProdutorSerializer(
        many=True, read_only=True
    )

    class Meta:
        model = Produtor
        fields = [
            "nome",
            "slug",
            "comunidade",
            "descricao",
            "pedido_minimo_centavos",
            "produtos",
        ]


class PontoRetiradaSerializer(serializers.ModelSerializer):
    produtores = serializers.SlugRelatedField(
        many=True,
        read_only=True,
        slug_field="slug"
    )

    class Meta:
        model = PontoRetirada
        fields = [
            "id", "nome", "municipio",
            "endereco", "horario", "produtores",
        ]


class PainelProdutoSerializer(serializers.ModelSerializer):
    unidade = serializers.SlugRelatedField(
        slug_field="sigla", read_only=True
    )

    class Meta:
        model = Produto
        fields = ["slug", "nome", "preco_centavos", "estoque", "unidade"]



class ItemPedidoProdutorSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemPedido
        fields = [
            "nome_produto",
            "nome_unidade",
            "quantidade",
            "preco_unitario_centavos",
        ]


class PedidoProdutorSerializer(serializers.ModelSerializer):
    codigo = serializers.UUIDField(read_only=True)
    criado_em = serializers.DateTimeField(read_only=True)
    ponto_retirada = serializers.CharField(
        source="ponto_retirada.nome", read_only=True
    )
    itens = ItemPedidoProdutorSerializer(
        source="itens_do_produtor", many=True, read_only=True
    )
    total_centavos = serializers.SerializerMethodField()

    class Meta:
        model = Pedido
        fields = [
            "codigo",
            "criado_em",
            "comprador",
            "ponto_retirada",
            "itens",
            "total_centavos",
        ]

    def get_total_centavos(self, pedido):
        from decimal import Decimal, ROUND_HALF_UP

        total = sum(
            (
                Decimal(item.quantidade)
                * item.preco_unitario_centavos
                for item in pedido.itens_do_produtor
            ),
            Decimal("0"),
        )
        return int(total.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
