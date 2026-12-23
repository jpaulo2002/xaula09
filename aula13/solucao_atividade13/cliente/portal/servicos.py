"""Comunicação do portal comprador com a API AgroFeira."""
import logging
import os
import time

import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)
API = os.environ["API_URL"].rstrip("/")
CABECALHOS = {"Authorization": f"Token {os.environ['API_TOKEN']}"}
TEMPO_LIMITE = 5
UM_MINUTO = 60


def _pedir(metodo, caminho, **opcoes):
    url = f"{API}{caminho}"
    inicio = time.perf_counter()
    logger.info("-> %s %s", metodo, url)
    try:
        resposta = requests.request(
            metodo, url, headers=CABECALHOS,
            timeout=TEMPO_LIMITE, **opcoes
        )
    except requests.RequestException as erro:
        logger.warning("<- sem resposta de %s: %r", url, erro)
        return None

    duracao = (time.perf_counter() - inicio) * 1000
    logger.info("<- %s %s em %.0f ms", resposta.status_code, url, duracao)
    return resposta


def _listar_todas_as_paginas(caminho):
    resultados = []
    proxima = caminho

    while proxima:
        resposta = _pedir("GET", proxima)
        if resposta is None or resposta.status_code != 200:
            return None

        dados = resposta.json()
        if isinstance(dados, list):
            resultados.extend(dados)
            break

        resultados.extend(dados.get("results", []))
        proxima = dados.get("next")

        # Aceita URLs absolutas retornadas pela paginação da API.
        if proxima and proxima.startswith(API):
            proxima = proxima[len(API):]

    return resultados


def produtos_da_api():
    dados = cache.get("portal:produtos")
    if dados is not None:
        return dados

    dados = _listar_todas_as_paginas("/produtos/")
    if dados is not None:
        cache.set("portal:produtos", dados, UM_MINUTO)
    return dados


def pontos_da_api():
    dados = cache.get("portal:pontos")
    if dados is not None:
        return dados

    dados = _listar_todas_as_paginas("/pontos-retirada/")
    if dados is not None:
        cache.set("portal:pontos", dados, UM_MINUTO)
    return dados


def criar_pedido_na_api(comprador, telefone, ponto, produto, quantidade):
    corpo = {
        "comprador": comprador,
        "telefone": telefone,
        "ponto_retirada": int(ponto),
        "itens": [{"produto": produto, "quantidade": quantidade}],
    }
    resposta = _pedir("POST", "/pedidos/", json=corpo)

    if resposta is None:
        return "indisponivel", None
    if resposta.status_code == 201:
        return "criado", resposta.json()
    if resposta.status_code == 400:
        return "recusado", resposta.json()

    logger.error("API respondeu %s: %s", resposta.status_code, resposta.text[:200])
    return "indisponivel", None
