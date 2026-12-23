from collections import defaultdict

from django.core.mail import send_mail
from django.tasks import task
from django.template.loader import render_to_string

from .models import ItemPedido, Pedido


@task
def enviar_confirmacao(pedido_id):
    """Envia confirmação ao comprador, se ele informou e-mail."""
    pedido = Pedido.objects.select_related("ponto_retirada").get(pk=pedido_id)
    if not pedido.email:
        return "sem e-mail"

    corpo = render_to_string(
        "pedidos/email_confirmacao.txt",
        {"pedido": pedido, "itens": pedido.itens.all()},
    )
    assunto = f"AgroFeira: recebemos o seu pedido {str(pedido.codigo)[:8]}"
    send_mail(assunto, corpo, None, [pedido.email])
    return f"enviado para {pedido.email}"


@task
def avisar_produtores(pedido_id):
    """Envia a cada produtor somente os itens que pertencem a ele."""
    pedido = Pedido.objects.select_related("ponto_retirada").get(pk=pedido_id)
    itens = (
        ItemPedido.objects.filter(pedido_id=pedido_id, produto__isnull=False)
        .select_related("produto__produtor__usuario")
    )

    por_produtor = defaultdict(list)
    produtores = {}

    for item in itens:
        produtor = item.produto.produtor
        usuario = produtor.usuario
        if usuario and usuario.email:
            por_produtor[produtor.pk].append(item)
            produtores[produtor.pk] = produtor

    enviados = 0
    for produtor_id, itens_produtor in por_produtor.items():
        produtor = produtores[produtor_id]
        corpo = render_to_string(
            "pedidos/email_produtor.txt",
            {
                "pedido": pedido,
                "produtor": produtor,
                "itens": itens_produtor,
            },
        )
        assunto = (
            f"AgroFeira: pedido {str(pedido.codigo)[:8]} "
            "com produtos seus"
        )
        enviados += send_mail(
            assunto, corpo, None, [produtor.usuario.email]
        )

    return enviados
