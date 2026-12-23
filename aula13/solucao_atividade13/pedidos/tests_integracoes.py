from unittest.mock import Mock, patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from .integracoes import (
    CHAVE_CACHE,
    TEMPO_CACHE,
    TEMPO_LIMITE,
    URL_MUNICIPIOS,
    endereco_por_cep,
    municipios_do_para,
)
from .forms import PontoRetiradaForm
from .models import PontoRetirada


class EnderecoPorCepTests(SimpleTestCase):
    @patch("pedidos.integracoes.requests.get")
    def test_consulta_cep_com_hifen(self, get):
        resposta = Mock()
        resposta.json.return_value = {
            "cep": "66000-000",
            "logradouro": "Rua das Flores",
            "bairro": "Centro",
            "localidade": "Belém",
            "uf": "PA",
        }
        get.return_value = resposta

        resultado = endereco_por_cep("66000-000")

        self.assertEqual(resultado, {
            "logradouro": "Rua das Flores",
            "bairro": "Centro",
            "localidade": "Belém",
            "uf": "PA",
        })
        get.assert_called_once()
        self.assertEqual(get.call_args.kwargs["timeout"], TEMPO_LIMITE)
        self.assertIn("AgroFeira", get.call_args.kwargs["headers"]["User-Agent"])

    @patch("pedidos.integracoes.requests.get")
    def test_consulta_cep_sem_hifen(self, get):
        resposta = Mock()
        resposta.json.return_value = {
            "logradouro": "Avenida Central",
            "bairro": "Centro",
            "localidade": "Belém",
            "uf": "PA",
        }
        get.return_value = resposta

        resultado = endereco_por_cep("66000000")

        self.assertEqual(resultado["localidade"], "Belém")
        self.assertIn("/66000000/json/", get.call_args.args[0])

    @patch("pedidos.integracoes.requests.get")
    def test_cep_invalido_nao_faz_requisicao(self, get):
        for cep in ("123", "123456789", "abcde-fgh", "", None):
            with self.subTest(cep=cep):
                self.assertIsNone(endereco_por_cep(cep))
        get.assert_not_called()

    @patch("pedidos.integracoes.requests.get")
    def test_cep_nao_encontrado(self, get):
        resposta = Mock()
        resposta.json.return_value = {"erro": True}
        get.return_value = resposta

        self.assertIsNone(endereco_por_cep("99999999"))

    @patch("pedidos.integracoes.requests.get")
    def test_falha_http_retorna_none(self, get):
        get.side_effect = requests.RequestException("falha HTTP")
        self.assertIsNone(endereco_por_cep("66000000"))

    @patch("pedidos.integracoes.requests.get")
    def test_timeout_retorna_none(self, get):
        get.side_effect = requests.Timeout("tempo esgotado")
        self.assertIsNone(endereco_por_cep("66000000"))

    @patch("pedidos.integracoes.requests.get")
    def test_json_invalido_retorna_none(self, get):
        resposta = Mock()
        resposta.json.side_effect = ValueError("JSON inválido")
        get.return_value = resposta

        self.assertIsNone(endereco_por_cep("66000000"))

    @patch("pedidos.integracoes.requests.get")
    def test_resposta_com_formato_invalido_retorna_none(self, get):
        resposta = Mock()
        resposta.json.return_value = ["resposta", "inválida"]
        get.return_value = resposta

        self.assertIsNone(endereco_por_cep("66000000"))


    @patch("pedidos.integracoes.requests.get")
    def test_status_http_500_retorna_none(self, get):
        resposta = requests.Response()
        resposta.status_code = 500
        resposta.url = "https://viacep.com.br/ws/66000000/json/"
        resposta._content = (
            b'{"logradouro":"Rua Central","bairro":"Centro",'
            b'"localidade":"Belem","uf":"PA"}'
        )
        resposta.headers["content-type"] = "application/json"
        get.return_value = resposta

        self.assertIsNone(endereco_por_cep("66000000"))


class MunicipiosDoParaTests(TestCase):
    def setUp(self):
        cache.clear()

    @patch("pedidos.integracoes.requests.get")
    def test_retorna_municipios_ordenados_e_guarda_cache(self, get):
        resposta = Mock()
        resposta.json.return_value = [{"nome": "Belém"}, {"nome": "Ananindeua"}]
        get.return_value = resposta

        resultado = municipios_do_para()

        self.assertEqual(resultado, ["Ananindeua", "Belém"])
        self.assertEqual(cache.get(CHAVE_CACHE), resultado)

    @patch("pedidos.integracoes.requests.get")
    def test_usa_cache_sem_nova_requisicao(self, get):
        cache.set(CHAVE_CACHE, ["Belém"], TEMPO_CACHE)

        self.assertEqual(municipios_do_para(), ["Belém"])
        get.assert_not_called()

    @patch("pedidos.integracoes.requests.get")
    def test_falha_na_api_retorna_none(self, get):
        get.side_effect = requests.RequestException("sem conexão")

        self.assertIsNone(municipios_do_para())
        self.assertIsNone(cache.get(CHAVE_CACHE))


class PontoRetiradaViaCepFormTests(SimpleTestCase):
    @patch("pedidos.forms.municipios_do_para", return_value=["Belém"])
    @patch("pedidos.forms.endereco_por_cep")
    def test_formulario_preenche_endereco_e_municipio(self, consulta, municipios):
        consulta.return_value = {
            "logradouro": "Rua das Flores",
            "bairro": "Centro",
            "localidade": "Belém",
            "uf": "PA",
        }

        form = PontoRetiradaForm(data={
            "nome": "Ponto Central",
            "cep": "66000000",
            "municipio": "Belém",
            "endereco": "",
            "horario": "8h às 17h",
        })

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["endereco"], "Rua das Flores, Centro")
        self.assertEqual(form.cleaned_data["municipio"], "Belém")

    @patch("pedidos.forms.municipios_do_para", return_value=None)
    @patch("pedidos.forms.endereco_por_cep", return_value=None)
    def test_formulario_permite_endereco_manual_se_api_falhar(self, consulta, municipios):
        form = PontoRetiradaForm(data={
            "nome": "Ponto Manual",
            "cep": "66000000",
            "municipio": "Belém",
            "endereco": "Rua informada manualmente",
            "horario": "8h às 17h",
        })

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(
            form.cleaned_data["endereco"],
            "Rua informada manualmente",
        )


class PontoRetiradaComportamentoTests(TestCase):
    def setUp(self):
        cache.clear()

    def resposta_json(self, dados, status=200, url=""):
        resposta = requests.Response()
        resposta.status_code = status
        resposta.url = url
        resposta.headers["content-type"] = "application/json"
        import json
        resposta._content = json.dumps(dados).encode("utf-8")
        return resposta

    def responder(self, url, **kwargs):
        if "servicodados.ibge.gov.br" in url:
            return self.resposta_json(
                [{"nome": "Belém"}],
                url=url,
            )
        if "viacep.com.br" in url:
            return self.resposta_json(
                {
                    "logradouro": "Rua das Flores",
                    "bairro": "Centro",
                    "localidade": "Belém",
                    "uf": "PA",
                },
                url=url,
            )
        raise AssertionError("URL inesperada: " + url)

    @patch("pedidos.integracoes.requests.get")
    def test_cep_preenche_endereco_e_salva_ponto(self, get):
        get.side_effect = self.responder
        form = PontoRetiradaForm(data={
            "nome": "Ponto ViaCEP",
            "cep": "66000-000",
            "municipio": "Belém",
            "endereco": "",
            "horario": "8h às 17h",
        })

        self.assertTrue(form.is_valid(), form.errors)
        ponto = form.save()
        self.assertEqual(ponto.endereco, "Rua das Flores, Centro")
        self.assertEqual(PontoRetirada.objects.count(), 1)

    @patch("pedidos.integracoes.requests.get")
    def test_falha_viacep_com_endereco_vazio_nao_salva(self, get):
        def responder_com_falha(url, **kwargs):
            if "servicodados.ibge.gov.br" in url:
                return self.resposta_json([{"nome": "Belém"}], url=url)
            raise requests.Timeout("ViaCEP indisponível")

        get.side_effect = responder_com_falha
        form = PontoRetiradaForm(data={
            "nome": "Ponto sem endereço",
            "cep": "66000000",
            "municipio": "Belém",
            "endereco": "",
            "horario": "8h às 17h",
        })

        self.assertFalse(form.is_valid())
        self.assertIn("endereco", form.errors)
        self.assertEqual(PontoRetirada.objects.count(), 0)

    @patch("pedidos.integracoes.requests.get")
    def test_endereco_manual_salva_sem_consultar_viacep(self, get):
        get.side_effect = self.responder
        form = PontoRetiradaForm(data={
            "nome": "Ponto Manual",
            "cep": "",
            "municipio": "Belém",
            "endereco": "Rua informada manualmente",
            "horario": "8h às 17h",
        })

        self.assertTrue(form.is_valid(), form.errors)
        ponto = form.save()
        self.assertEqual(ponto.endereco, "Rua informada manualmente")
        self.assertEqual(PontoRetirada.objects.count(), 1)
        self.assertFalse(
            any("viacep.com.br" in chamada.args[0]
                for chamada in get.call_args_list)
        )

    @patch("pedidos.integracoes.requests.get")
    def test_cep_malformado_nao_consulta_viacep(self, get):
        get.side_effect = self.responder
        form = PontoRetiradaForm(data={
            "nome": "Ponto CEP inválido",
            "cep": "660-00000",
            "municipio": "Belém",
            "endereco": "",
            "horario": "8h às 17h",
        })

        self.assertFalse(form.is_valid())
        self.assertIn("cep", form.errors)
        self.assertFalse(
            any("viacep.com.br" in chamada.args[0]
                for chamada in get.call_args_list)
        )
        self.assertEqual(PontoRetirada.objects.count(), 0)
