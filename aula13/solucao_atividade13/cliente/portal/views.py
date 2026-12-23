from django.shortcuts import render
from . import servicos


def catalogo(request):
    produtos = servicos.produtos_da_api()
    return render(request, "portal/catalogo.html", {
        "produtos": produtos,
        "indisponivel": produtos is None,
    })


def fazer_pedido(request):
    produtos = servicos.produtos_da_api()
    pontos = servicos.pontos_da_api()
    contexto = {
        "produtos": produtos or [],
        "pontos": pontos or [],
        "indisponivel": produtos is None or pontos is None,
    }

    if request.method == "POST":
        comprador = request.POST.get("comprador", "").strip()
        telefone = request.POST.get("telefone", "").strip()
        ponto = request.POST.get("ponto", "").strip()
        produto = request.POST.get("produto", "").strip()
        quantidade = request.POST.get("quantidade", "").strip()

        if not all([comprador, telefone, ponto, produto, quantidade]):
            contexto["erro"] = "Preencha todos os campos."
            return render(request, "portal/pedido.html", contexto)

        if not any(str(p.get("id")) == ponto for p in contexto["pontos"]):
            contexto["erro"] = "Selecione um ponto de retirada válido."
            return render(request, "portal/pedido.html", contexto)

        if not any(p.get("slug") == produto for p in contexto["produtos"]):
            contexto["erro"] = "Selecione um produto válido."
            return render(request, "portal/pedido.html", contexto)

        estado, dado = servicos.criar_pedido_na_api(
            comprador, telefone, ponto, produto, quantidade
        )

        if estado == "criado":
            return render(request, "portal/pedido_feito.html", {"pedido": dado})

        if estado == "recusado":
            contexto["erros"] = dado
            contexto["erro"] = "A API não aceitou o pedido. Confira os dados e tente novamente."
        else:
            contexto["erro"] = "Não foi possível comunicar com a feira. Tente novamente em instantes."

    return render(request, "portal/pedido.html", contexto)
