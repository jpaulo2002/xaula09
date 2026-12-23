import re
from django import forms
from .integracoes import endereco_por_cep, municipios_do_para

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
        fields = ["comprador", "telefone", "email", "ponto_retirada"]


class PontoRetiradaForm(forms.ModelForm):
    class Meta:
        model = PontoRetirada
        fields = ["nome", "cep", "municipio", "endereco", "horario"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["cep"].help_text = (
            "Pode ficar em branco se você informar o endereço. "
            "Se preenchido, a ViaCEP tentará completar o endereço."
        )
        self.fields["endereco"].required = False
        self.fields["endereco"].help_text = (
            "Pode ficar em branco para ser preenchido pelo CEP."
        )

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

    def clean_cep(self):
        cep = self.cleaned_data.get("cep", "")
        if cep and re.fullmatch(r"\d{5}-?\d{3}", cep) is None:
            raise forms.ValidationError(
                "Informe um CEP com 8 dígitos, com ou sem hífen."
            )
        return cep

    def clean(self):
        dados = super().clean()

        # Endereço digitado manualmente tem prioridade:
        # não consulta a ViaCEP.
        endereco_digitado = (dados.get("endereco") or "").strip()
        if endereco_digitado:
            dados["endereco"] = endereco_digitado
            return dados

        cep = dados.get("cep")
        if cep:
            resultado = endereco_por_cep(cep)

            if resultado:
                logradouro = (resultado.get("logradouro") or "").strip()
                bairro = (resultado.get("bairro") or "").strip()
                partes = [parte for parte in (logradouro, bairro) if parte]

                if partes:
                    dados["endereco"] = ", ".join(partes)

                municipio = (resultado.get("localidade") or "").strip()
                if municipio:
                    dados["municipio"] = municipio

        if not (dados.get("endereco") or "").strip():
            self.add_error(
                "endereco",
                "Informe o endereço ou utilize um CEP que retorne rua ou bairro."
            )

        return dados
