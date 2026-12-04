"""Integração com a API de municípios do IBGE."""

import logging

import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)

TEMPO_LIMITE = 5
CHAVE_CACHE = "agrofeira_municipios_para"
TEMPO_CACHE = 60 * 60 * 24

URL_MUNICIPIOS = (
    "https://servicodados.ibge.gov.br/api/v1/"
    "localidades/estados/15/municipios"
)


def municipios_do_para():
    """Retorna os municípios do Pará ou None em caso de falha."""

    municipios_cache = cache.get(CHAVE_CACHE)

    if municipios_cache is not None:
        return municipios_cache

    try:
        resposta = requests.get(
            URL_MUNICIPIOS,
            timeout=TEMPO_LIMITE,
            headers={
                "User-Agent": "AgroFeira/1.0"
            },
        )

        resposta.raise_for_status()
        dados = resposta.json()

        if not isinstance(dados, list) or not dados:
            raise ValueError("Formato inesperado na resposta do IBGE.")

        municipios = []

        for item in dados:
            if not isinstance(item, dict):
                raise ValueError("Registro inválido na resposta do IBGE.")

            nome = item.get("nome")

            if not isinstance(nome, str) or not nome.strip():
                raise ValueError("Nome de município inválido.")

            municipios.append(nome.strip())

        if not municipios:
            raise ValueError("A API não retornou municípios.")

        municipios.sort()

        cache.set(CHAVE_CACHE, municipios, TEMPO_CACHE)

        return municipios

    except (requests.RequestException, ValueError, TypeError, AttributeError):
        logger.exception("Não foi possível consultar os municípios do Pará.")
        return None
