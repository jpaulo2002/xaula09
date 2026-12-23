from decimal import Decimal

from rest_framework import status
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core import mail
from django.test import override_settings
from unittest.mock import patch
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase
from rest_framework.throttling import AnonRateThrottle

from catalogo.models import (
    Categoria, JanelaSafra, Produto, Produtor, Unidade
)
from pedidos.models import Pedido, PontoRetirada


class DadosDaFeira(APITestCase):
    @classmethod
    def setUpTestData(cls):
        mandioca = Categoria.objects.create(
            nome="Mandioca", slug="mandioca"
        )
        frutas = Categoria.objects.create(
            nome="Frutas", slug="frutas"
        )

        quilo = Unidade.objects.create(
            nome="quilo", sigla="kg", fracionavel=True
        )
        cacho = Unidade.objects.create(
            nome="cacho", sigla="cacho", fracionavel=False
        )

        cls.tonico = Produtor.objects.create(
            nome="Seu Tonico",
            slug="seu-tonico",
            comunidade="Uraim",
            caf="T1",
            formas_pagamento="Pix",
            chave_pix="x",
            pedido_minimo_centavos=2000,
        )

        cls.farinha = Produto.objects.create(
            nome="Farinha seca",
            slug="farinha-seca",
            categoria=mandioca,
            produtor=cls.tonico,
            unidade=quilo,
            preco_centavos=1000,
            estoque=10,
        )

        cls.banana = Produto.objects.create(
            nome="Banana prata",
            slug="banana-prata",
            categoria=frutas,
            produtor=cls.tonico,
            unidade=cacho,
            preco_centavos=2500,
            estoque=5,
        )

        JanelaSafra.objects.create(
            produto=cls.farinha,
            mes_inicio=1,
            mes_fim=12,
            situacao="disponivel",
        )

        JanelaSafra.objects.create(
            produto=cls.banana,
            mes_inicio=6,
            mes_fim=8,
            situacao="pico",
        )

        cls.ponto = PontoRetirada.objects.create(
            nome="Feira do Produtor",
            endereco="Rua A, 1",
            horario="sábado",
        )
        cls.ponto.produtores.add(cls.tonico)

        comprador = User.objects.create_user("portal", password="x")
        token = Token.objects.create(user=comprador)
        cls.com_token = {
            "HTTP_AUTHORIZATION": f"Token {token.key}"
        }

    def pedir(self, *itens):
        dados = {
            "comprador": "Ana",
            "telefone": "91 90000-0000",
            "ponto_retirada": self.ponto.pk,
            "itens": [
                {"produto": slug, "quantidade": q}
                for slug, q in itens
            ],
        }

        return self.client.post(
            "/api/pedidos/", dados, format="json", **self.com_token
        )


# ==========================================================
# TESTES ORIGINAIS DA APOSTILA 11
# ==========================================================

class ProdutosApiTests(DadosDaFeira):

    def test_lista_e_paginada(self):
        resposta = self.client.get("/api/produtos/")

        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        self.assertEqual(resposta.data["count"], 2)
        self.assertEqual(len(resposta.data["results"]), 2)

    def test_lista_sem_n_mais_1(self):
        with self.assertNumQueries(4):
            self.client.get("/api/produtos/")

    def test_detalhe_por_slug_traz_produtor_unidade_e_safras(self):
        resposta = self.client.get(
            "/api/produtos/farinha-seca/"
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        self.assertEqual(
            resposta.data["produtor"]["slug"], "seu-tonico"
        )
        self.assertEqual(
            resposta.data["unidade"]["sigla"], "kg"
        )
        self.assertEqual(
            resposta.data["safras"][0]["situacao"], "disponivel"
        )
        self.assertTrue(resposta.data["disponivel_agora"])

    def test_slug_que_nao_existe_e_404(self):
        resposta = self.client.get(
            "/api/produtos/nao-existe/"
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_404_NOT_FOUND
        )

    def test_busca_pelo_nome(self):
        resposta = self.client.get(
            "/api/produtos/", {"search": "banana"}
        )

        self.assertEqual(
            [p["slug"] for p in resposta.data["results"]],
            ["banana-prata"],
        )

    def test_ordena_pelo_preco(self):
        resposta = self.client.get(
            "/api/produtos/",
            {"ordering": "-preco_centavos"},
        )

        self.assertEqual(
            resposta.data["results"][0]["slug"],
            "banana-prata",
        )

    def test_filtra_pela_categoria(self):
        resposta = self.client.get(
            "/api/produtos/", {"categoria": "frutas"}
        )

        self.assertEqual(
            [p["slug"] for p in resposta.data["results"]],
            ["banana-prata"],
        )

    def test_mes_filtra_pela_safra(self):
        resposta = self.client.get(
            "/api/produtos/", {"mes": 3}
        )

        self.assertEqual(
            [p["slug"] for p in resposta.data["results"]],
            ["farinha-seca"],
        )

    def test_mes_invalido_e_400(self):
        resposta = self.client.get(
            "/api/produtos/", {"mes": 13}
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertIn("mes", resposta.data)

    def test_catalogo_e_so_leitura(self):
        resposta = self.client.post(
            "/api/produtos/",
            {"nome": "X"},
            format="json",
            **self.com_token
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class PedidosApiTests(DadosDaFeira):

    def test_cria_o_pedido_e_baixa_o_estoque(self):
        resposta = self.pedir(
            ("farinha-seca", "2.5")
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_201_CREATED
        )
        self.assertIn("codigo", resposta.data)
        self.assertNotIn("telefone", resposta.data)

        self.farinha.refresh_from_db()

        self.assertEqual(
            self.farinha.estoque, Decimal("7.5")
        )

    def test_consulta_pelo_codigo(self):
        resposta_criacao = self.pedir(
            ("farinha-seca", "3")
        )

        codigo = resposta_criacao.data["codigo"]

        resposta = self.client.get(
            f"/api/pedidos/{codigo}/", **self.com_token
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        self.assertEqual(
            resposta.data["itens_do_pedido"][0]["nome_produto"],
            "Farinha seca",
        )

    def test_quantidade_quebrada_de_unidade_inteira_e_400(self):
        resposta = self.pedir(
            ("banana-prata", "1.5")
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertIn(
            "inteiro", str(resposta.data["itens"])
        )
        self.assertFalse(Pedido.objects.exists())

    def test_nao_existe_lista_de_pedidos(self):
        resposta = self.client.get("/api/pedidos/", **self.com_token)

        self.assertEqual(
            resposta.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


# ==========================================================
# TESTES ADICIONAIS DA ATIVIDADE 11
# ==========================================================

class RegrasAdicionaisPedidoTests(DadosDaFeira):

    def test_estoque_insuficiente_responde_400_sem_baixar_estoque(self):
        estoque_original = self.farinha.estoque

        resposta = self.pedir(
            ("farinha-seca", "11")
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_400_BAD_REQUEST
        )

        self.farinha.refresh_from_db()

        self.assertEqual(
            self.farinha.estoque, estoque_original
        )
        self.assertFalse(Pedido.objects.exists())

    def test_pedido_minimo_responde_400_sem_gravar_pedido(self):
        resposta = self.pedir(
            ("farinha-seca", "1")
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_400_BAD_REQUEST
        )
        self.assertIn("itens", resposta.data)
        self.assertIn(
            "mínimo", str(resposta.data["itens"]).lower()
        )
        self.assertFalse(Pedido.objects.exists())

    def test_codigo_de_pedido_inexistente_e_404(self):
        resposta = self.client.get(
            "/api/pedidos/00000000-0000-0000-0000-000000000000/",
            **self.com_token
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_404_NOT_FOUND
        )


class ProdutoresApiTests(DadosDaFeira):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()

        cls.outro_produtor = Produtor.objects.create(
            nome="Dona Graça",
            slug="dona-graca",
            comunidade="Colônia",
            caf="T2",
            formas_pagamento="Pix",
            chave_pix="y",
            pedido_minimo_centavos=0,
        )

        cls.outro_produto = Produto.objects.create(
            nome="Mel",
            slug="mel",
            categoria=Categoria.objects.get(slug="frutas"),
            produtor=cls.outro_produtor,
            unidade=Unidade.objects.get(sigla="kg"),
            preco_centavos=3000,
            estoque=8,
        )

    def test_lista_de_produtores(self):
        resposta = self.client.get("/api/produtores/")

        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        self.assertEqual(resposta.data["count"], 2)

        slugs = [
            item["slug"] for item in resposta.data["results"]
        ]
        self.assertIn("seu-tonico", slugs)
        self.assertIn("dona-graca", slugs)

    def test_usuario_nao_aparece_na_lista(self):
        resposta = self.client.get("/api/produtores/")

        for produtor in resposta.data["results"]:
            self.assertNotIn("usuario", produtor)

    def test_detalhe_do_produtor_traz_produtos(self):
        resposta = self.client.get(
            "/api/produtores/seu-tonico/"
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        self.assertEqual(resposta.data["slug"], "seu-tonico")
        self.assertEqual(len(resposta.data["produtos"]), 2)
        self.assertNotIn("usuario", resposta.data)

        produto = resposta.data["produtos"][0]

        self.assertIn("slug", produto)
        self.assertIn("nome", produto)
        self.assertIn("preco_centavos", produto)
        self.assertIn("unidade", produto)

    def test_slug_de_produtor_inexistente_e_404(self):
        resposta = self.client.get(
            "/api/produtores/nao-existe/"
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_404_NOT_FOUND
        )

    def test_detalhe_de_produtores_sem_n_mais_1(self):
        # Seu Tonico tem dois produtos; Dona Graça tem um.
        # Ambos devem usar duas consultas no detalhe.
        with self.assertNumQueries(2):
            self.client.get("/api/produtores/seu-tonico/")

        with self.assertNumQueries(2):
            self.client.get("/api/produtores/dona-graca/")

    def test_produtores_sao_somente_leitura(self):
        resposta = self.client.post(
            "/api/produtores/",
            {"nome": "Novo produtor"},
            format="json",
            **self.com_token
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class PontosApiTests(DadosDaFeira):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()

        cls.outro_produtor = Produtor.objects.create(
            nome="Dona Graça",
            slug="dona-graca",
            comunidade="Colônia",
            caf="T3",
            formas_pagamento="Pix",
            chave_pix="z",
            pedido_minimo_centavos=0,
        )

        cls.outro_ponto = PontoRetirada.objects.create(
            nome="Ponto da Colônia",
            municipio="Paragominas",
            endereco="Rua B, 2",
            horario="domingo",
        )
        cls.outro_ponto.produtores.add(cls.outro_produtor)

    def test_lista_de_pontos_com_slugs_dos_produtores(self):
        resposta = self.client.get("/api/pontos-retirada/")

        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        self.assertEqual(resposta.data["count"], 2)

        ponto = next(
            p for p in resposta.data["results"]
            if p["nome"] == "Feira do Produtor"
        )

        self.assertEqual(
            ponto["produtores"], ["seu-tonico"]
        )

    def test_filtro_por_produtor(self):
        resposta = self.client.get(
            "/api/pontos-retirada/",
            {"produtor": "seu-tonico"},
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        self.assertEqual(resposta.data["count"], 1)
        self.assertEqual(
            resposta.data["results"][0]["nome"],
            "Feira do Produtor",
        )

    def test_produtor_inexistente_retorna_lista_vazia(self):
        resposta = self.client.get(
            "/api/pontos-retirada/",
            {"produtor": "nao-existe"},
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        self.assertEqual(resposta.data["count"], 0)
        self.assertEqual(resposta.data["results"], [])

    def test_lista_de_pontos_sem_n_mais_1(self):
        with self.assertNumQueries(3):
            self.client.get("/api/pontos-retirada/")

    def test_detalhe_de_ponto(self):
        resposta = self.client.get(
            f"/api/pontos-retirada/{self.ponto.pk}/"
        )

        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        self.assertEqual(
            resposta.data["produtores"], ["seu-tonico"]
        )

    def test_pontos_sao_somente_leitura(self):
        resposta = self.client.post(
            "/api/pontos-retirada/",
            {"nome": "Novo ponto"},
            format="json",
            **self.com_token
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class TokenApiTests(DadosDaFeira):
    def test_usuario_e_senha_viram_token(self):
        resposta = self.client.post(
            "/api/token/",
            {"username": "portal", "password": "x"},
        )
        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertEqual(
            resposta.data["token"],
            self.com_token["HTTP_AUTHORIZATION"][6:],
        )

    def test_senha_errada_e_400(self):
        resposta = self.client.post(
            "/api/token/",
            {"username": "portal", "password": "errada"},
        )
        self.assertEqual(
            resposta.status_code, status.HTTP_400_BAD_REQUEST
        )

    def test_pedido_sem_token_e_401(self):
        resposta = self.client.post(
            "/api/pedidos/", {}, format="json"
        )
        self.assertEqual(
            resposta.status_code, status.HTTP_401_UNAUTHORIZED
        )
        self.assertEqual(resposta.headers["WWW-Authenticate"], "Token")

    def test_token_inventado_e_401(self):
        resposta = self.client.post(
            "/api/pedidos/",
            {},
            format="json",
            HTTP_AUTHORIZATION="Token inventado",
        )
        self.assertEqual(
            resposta.status_code, status.HTTP_401_UNAUTHORIZED
        )
        self.assertFalse(Pedido.objects.exists())

    def test_consulta_de_pedido_sem_token_e_401(self):
        codigo = self.pedir(("farinha-seca", "3")).data["codigo"]
        resposta = self.client.get(f"/api/pedidos/{codigo}/")
        self.assertEqual(
            resposta.status_code, status.HTTP_401_UNAUTHORIZED
        )

    def test_leitura_continua_publica(self):
        for caminho in [
            "/api/produtos/",
            "/api/produtores/",
            "/api/pontos-retirada/",
        ]:
            self.assertEqual(
                self.client.get(caminho).status_code,
                status.HTTP_200_OK,
            )


class PainelApiTests(DadosDaFeira):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        dono = User.objects.create_user("tonico", password="x")
        cls.tonico.usuario = dono
        cls.tonico.save()
        cls.do_tonico = {
            "HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=dono).key}"
        }

    def test_painel_sem_token_e_401(self):
        resposta = self.client.get("/api/painel/produtos/")
        self.assertEqual(
            resposta.status_code, status.HTTP_401_UNAUTHORIZED
        )

    def test_comprador_sem_ficha_de_produtor_e_403(self):
        resposta = self.client.get(
            "/api/painel/produtos/", **self.com_token
        )
        self.assertEqual(
            resposta.status_code, status.HTTP_403_FORBIDDEN
        )

    def test_lista_so_os_produtos_do_dono(self):
        outro = Produtor.objects.create(
            nome="Dona Graça",
            slug="dona-graca",
            comunidade="Centro",
            caf="G1",
            formas_pagamento="Pix",
            chave_pix="y",
        )
        Produto.objects.create(
            nome="Mel",
            slug="mel",
            categoria=self.farinha.categoria,
            produtor=outro,
            unidade=self.farinha.unidade,
            preco_centavos=3000,
            estoque=4,
        )
        resposta = self.client.get(
            "/api/painel/produtos/", **self.do_tonico
        )
        self.assertEqual(
            resposta.status_code, status.HTTP_200_OK
        )
        slugs = sorted(
            item["slug"] for item in resposta.data["results"]
        )
        self.assertEqual(slugs, ["banana-prata", "farinha-seca"])


class LimiteDeTaxaTests(DadosDaFeira):
    def setUp(self):
        super().setUp()
        cache.clear()

    @patch.object(AnonRateThrottle, "THROTTLE_RATES", {"anon": "3/min"})
    def test_o_quarto_pedido_anonimo_e_429(self):
        codigos = [
            self.client.get("/api/produtos/").status_code
            for _ in range(4)
        ]
        self.assertEqual(codigos, [200, 200, 200, 429])

    @patch.object(AnonRateThrottle, "THROTTLE_RATES", {"anon": "3/min"})
    def test_429_diz_quando_tentar_de_novo(self):
        for _ in range(3):
            self.client.get("/api/produtos/")
        resposta = self.client.get("/api/produtos/")
        self.assertIn("Retry-After", resposta.headers)



# ==========================================================
# TESTES DO PAINEL DE PEDIDOS DO PRODUTOR - ATIVIDADE 13
# ==========================================================

class PainelPedidosProdutorTests(DadosDaFeira):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()

        tonico_user = User.objects.create_user(
            username="tonico_painel",
            password="senha-teste",
        )
        cls.tonico.usuario = tonico_user
        cls.tonico.save(update_fields=["usuario"])
        token_tonico = Token.objects.create(user=tonico_user)
        cls.token_tonico = token_tonico.key

        cls.outro_produtor = Produtor.objects.create(
            nome="Outra Produtora",
            slug="outra-produtora",
            comunidade="Comunidade B",
            caf="OUTRO-13",
            formas_pagamento="Pix",
            chave_pix="chave-outro",
            pedido_minimo_centavos=2000,
        )

        outro_user = User.objects.create_user(
            username="outro_produtor",
            password="senha-teste",
        )
        cls.outro_produtor.usuario = outro_user
        cls.outro_produtor.save(update_fields=["usuario"])

        cls.outro_produto = Produto.objects.create(
            nome="Produto de outra produtora",
            slug="produto-outra-produtora",
            categoria=cls.banana.categoria,
            produtor=cls.outro_produtor,
            unidade=cls.banana.unidade,
            preco_centavos=2500,
            estoque=10,
        )
        cls.ponto.produtores.add(cls.outro_produtor)

    def setUp(self):
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.token_tonico}"
        )

        proprio = self.pedir(("farinha-seca", "2"))
        outro = self.pedir(("produto-outra-produtora", "1"))

        self.assertEqual(proprio.status_code, status.HTTP_201_CREATED)
        self.assertEqual(outro.status_code, status.HTTP_201_CREATED)

        self.codigo_proprio = proprio.data["codigo"]
        self.codigo_outro = outro.data["codigo"]

    def test_produtor_autenticado_lista_apenas_seus_pedidos(self):
        resposta = self.client.get("/api/painel/pedidos/")

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        codigos = [item["codigo"] for item in resposta.data["results"]]

        self.assertIn(self.codigo_proprio, codigos)
        self.assertNotIn(self.codigo_outro, codigos)

        for pedido in resposta.data["results"]:
            for item in pedido["itens"]:
                self.assertNotEqual(
                    item["nome_produto"],
                    "Produto de outra produtora",
                )

    def test_produtor_consulta_detalhe_do_proprio_pedido(self):
        resposta = self.client.get(
            f"/api/painel/pedidos/{self.codigo_proprio}/"
        )

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertEqual(resposta.data["codigo"], self.codigo_proprio)
        self.assertEqual(
            resposta.data["itens"][0]["nome_produto"],
            "Farinha seca",
        )
        self.assertEqual(resposta.data["total_centavos"], 2000)

    def test_produtor_nao_consulta_pedido_de_outro_produtor(self):
        resposta = self.client.get(
            f"/api/painel/pedidos/{self.codigo_outro}/"
        )

        self.assertEqual(resposta.status_code, status.HTTP_404_NOT_FOUND)

    def test_usuario_comum_recebe_403(self):
        self.client.credentials(**self.com_token)
        resposta = self.client.get("/api/painel/pedidos/")

        self.assertEqual(
            resposta.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_usuario_anonimo_recebe_401(self):
        self.client.credentials()
        resposta = self.client.get("/api/painel/pedidos/")

        self.assertEqual(
            resposta.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_painel_e_somente_leitura(self):
        resposta_post = self.client.post(
            "/api/painel/pedidos/", {}, format="json"
        )
        resposta_patch = self.client.patch(
            f"/api/painel/pedidos/{self.codigo_proprio}/",
            {"comprador": "Alterado"},
            format="json",
        )

        self.assertEqual(
            resposta_post.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            resposta_patch.status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )



# ==========================================================
# TESTES DAS TAREFAS DE E-MAIL - ATIVIDADE 13
# ==========================================================

@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class TarefasDeEmailTests(DadosDaFeira):

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()

        usuario_tonico = User.objects.create_user(
            username="tonico_email",
            email="tonico@teste.com",
            password="senha-teste",
        )
        cls.tonico.usuario = usuario_tonico
        cls.tonico.save(update_fields=["usuario"])

        cls.outro_produtor = Produtor.objects.create(
            nome="Outra Produtora",
            slug="outra-produtora-email",
            comunidade="Comunidade B",
            caf="OUTRO-EMAIL",
            formas_pagamento="Pix",
            chave_pix="chave-outro",
            pedido_minimo_centavos=2000,
        )

        usuario_outro = User.objects.create_user(
            username="outra_produtora_email",
            email="outra@teste.com",
            password="senha-teste",
        )
        cls.outro_produtor.usuario = usuario_outro
        cls.outro_produtor.save(update_fields=["usuario"])

        cls.outro_produto = Produto.objects.create(
            nome="Produto da outra produtora",
            slug="produto-outra-produtora-email",
            categoria=cls.banana.categoria,
            produtor=cls.outro_produtor,
            unidade=cls.banana.unidade,
            preco_centavos=2500,
            estoque=10,
        )

        cls.ponto.produtores.add(cls.outro_produtor)

    def setUp(self):
        mail.outbox = []

        resposta = self.client.post(
            "/api/pedidos/",
            {
                "comprador": "Ana",
                "telefone": "91 90000-0000",
                "email": "ana@teste.com",
                "ponto_retirada": self.ponto.pk,
                "itens": [
                    {"produto": "farinha-seca", "quantidade": "2"},
                    {
                        "produto": "produto-outra-produtora-email",
                        "quantidade": "1",
                    },
                ],
            },
            format="json",
            **self.com_token,
        )

        self.assertEqual(
            resposta.status_code,
            status.HTTP_201_CREATED,
            resposta.data,
        )

        self.pedido = Pedido.objects.get(codigo=resposta.data["codigo"])

    def test_confirmacao_e_enviada_ao_comprador(self):
        from pedidos.tarefas import enviar_confirmacao

        resultado = enviar_confirmacao.func(self.pedido.pk)

        self.assertEqual(resultado, "enviado para ana@teste.com")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["ana@teste.com"])
        self.assertIn("AgroFeira", mail.outbox[0].subject)
        self.assertIn("Farinha seca", mail.outbox[0].body)
        self.assertIn("Produto da outra produtora", mail.outbox[0].body)

    def test_nao_envia_confirmacao_sem_email_do_comprador(self):
        from pedidos.tarefas import enviar_confirmacao

        self.pedido.email = ""
        self.pedido.save(update_fields=["email"])

        resultado = enviar_confirmacao.func(self.pedido.pk)

        self.assertEqual(resultado, "sem e-mail")
        self.assertEqual(len(mail.outbox), 0)

    def test_cada_produtor_recebe_somente_seus_itens(self):
        from pedidos.tarefas import avisar_produtores

        enviados = avisar_produtores.func(self.pedido.pk)

        self.assertEqual(enviados, 2)
        self.assertEqual(len(mail.outbox), 2)

        mensagens = {
            mensagem.to[0]: mensagem.body
            for mensagem in mail.outbox
        }

        corpo_tonico = mensagens["tonico@teste.com"]
        corpo_outro = mensagens["outra@teste.com"]

        self.assertIn("Farinha seca", corpo_tonico)
        self.assertNotIn("Produto da outra produtora", corpo_tonico)

        self.assertIn("Produto da outra produtora", corpo_outro)
        self.assertNotIn("Farinha seca", corpo_outro)
