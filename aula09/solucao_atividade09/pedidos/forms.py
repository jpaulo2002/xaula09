from django import forms
from .integracoes import municipios_do_para

from .models import Pedido, PontoRetirada
from .servicos import validar_quantidade


class AdicionarAoCarrinhoForm(forms.Form):
    quantidade = forms.DecimalField(max_digits=8, decimal_places=3)

    def __init__(self, *args, produto, **kwargs):
        super().__init__(*args, **kwargs)
        self.produto = produto
        passo = "0.001" if produto.unidade.fracionavel else "1"
        self.fields["quantidade"].widget.attrs.update({"min": passo, "step": passo})

    def clean_quantidade(self):
        quantidade = self.cleaned_data["quantidade"]
        if quantidade <= 0:
            raise forms.ValidationError("A quantidade tem que ser maior que zero.")
        return quantidade

    def clean(self):
        dados = super().clean()
        quantidade = dados.get("quantidade")
        if quantidade is not None:  # se o campo falhou, não há o que cruzar
            validar_quantidade(self.produto, quantidade)
        return dados


class FechamentoForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = ["comprador", "telefone", "ponto_retirada"]


class PontoRetiradaForm(forms.ModelForm):
    class Meta:
        model = PontoRetirada
        fields = ["nome", "municipio", "endereco", "horario"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        nomes = municipios_do_para()
        self.lista_indisponivel = nomes is None

        if self.lista_indisponivel:
            self.fields["municipio"] = forms.CharField(
                label="Município",
                max_length=60,
            )
        else:
            opcoes = [("", "(escolha o município)")]
            opcoes += [(nome, nome) for nome in nomes]
            self.fields["municipio"] = forms.ChoiceField(
                label="Município",
                choices=opcoes,
            )
