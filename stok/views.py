from decimal import Decimal, InvalidOperation
import json
from django.utils import timezone
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.conf import settings
from . import services
from django.db import transaction
from django.db.models import Case, DecimalField, ExpressionWrapper, F, FloatField, When
from django.db.models.functions import Cast
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from .forms import (ImportForm, MetricaForm, EscalaFormSet, FaixaFormSet, PropostaForm, ResultadoPropostaForm,
                    AvaliacaoFormSet, MidiaForm)
from . import lotes
from .models import AvaliacaoItem, ItemAvaliacao, MidiaVeiculo, Proposta
from .models import (Categoria, Loja, Marca, Metrica, StatusLaudo, Veiculo, Empresa)
from .precificacao import Regras, calcular_desconto, preco_unitario, precificar_lote, resumo_lote
from .relatorios import gerar_pdf_estoque, linha_pdf
from .forms import VeiculoObsForm
from . import laudo_pdf


def _form(request, form, titulo, voltar, fotos=False, geo=False):
    return render(request, "stok/form.html", {"form": form, "titulo": titulo, "voltar": voltar, "fotos": fotos, "geo": geo})


SELECTS = [("empresa", "Empresa", Empresa), ("categoria", "Categoria", Categoria),
           ("marca", "Marca", Marca), ("loja", "Loja", Loja)]


TAMANHOS_PAGINA = (10, 20, 30, 40, 50, 100)
TAMANHO_PADRAO = 20


def _decimal_filtro(valor):
    if valor in (None, ""):
        return None
    try:
        return Decimal(str(valor).replace(",", "."))
    except (InvalidOperation, ValueError):
        return None


def _filtrar_estoque(params):
    """Filtros do estoque. Margem em R$ = FIPE − preço mínimo; margem em % = (FIPE − mínimo) ÷ FIPE × 100.
    Ambas são calculadas no banco e ficam vazias quando não há FIPE."""
    qs = Veiculo.objects.filter(ativo=True).select_related("empresa", "categoria", "marca", "loja", "laudo")
    decimal = DecimalField(max_digits=18, decimal_places=4)
    com_fipe = lambda expr: Case(When(valor_fipe__gt=0, then=expr), default=None, output_field=decimal)
    # Em SQLite, dividir dois inteiros faz divisão inteira (16,67% virava 16%). Por isso a conta usa float.
    diferenca_float = Cast(F("valor_fipe"), FloatField()) - Cast(F("valor_chamada_com_desconto"), FloatField())
    fipe_float = Cast(F("valor_fipe"), FloatField())
    qs = qs.annotate(
        margem_valor=com_fipe(F("valor_fipe") - F("valor_chamada_com_desconto")),
        margem_pct=Case(When(valor_fipe__gt=0, then=ExpressionWrapper(
            diferenca_float * 100.0 / fipe_float, output_field=FloatField())),
            default=None, output_field=FloatField()))
    placa = params.get("placa", "").strip()
    if placa:
        qs = qs.filter(placa__icontains=placa)
    q = params.get("q", "").strip()  # busca geral (placa, modelo ou marca), mantida para compatibilidade
    if q:
        qs = qs.filter(Q(placa__icontains=q) | Q(modelo__icontains=q) | Q(marca__nome__icontains=q))
    # Marcas e lojas aceitam uma ou várias escolhas (parâmetros repetidos: marca=1&marca=2).
    for nome in ("marca", "loja"):
        ids = [int(v) for v in params.getlist(nome) if str(v).isdigit()]
        if ids:
            qs = qs.filter(**{f"{nome}_id__in": ids})
    for nome in ("empresa", "categoria"):
        valor = params.get(nome, "")
        if valor.isdigit():
            qs = qs.filter(**{f"{nome}_id": int(valor)})
    modelo = params.get("modelo", "").strip()
    if modelo:
        qs = qs.filter(modelo__icontains=modelo)
    for chave_min, chave_max, campo in (("km_min", "km_max", "km"),):
        minimo, maximo = _decimal_filtro(params.get(chave_min)), _decimal_filtro(params.get(chave_max))
        if minimo is not None:
            qs = qs.filter(**{f"{campo}__gte": minimo})
        if maximo is not None:
            qs = qs.filter(**{f"{campo}__lte": maximo})
    preco_max = _decimal_filtro(params.get("preco_max"))
    if preco_max is not None:
        qs = qs.filter(valor_chamada_com_desconto__lte=preco_max)
    margem_valor_min = _decimal_filtro(params.get("margem_valor_min"))
    if margem_valor_min is not None:
        qs = qs.filter(margem_valor__gte=margem_valor_min)
    margem_pct_min = _decimal_filtro(params.get("margem_min"))
    if margem_pct_min is not None:
        qs = qs.filter(margem_pct__gte=margem_pct_min)
    return qs


def _filtros_legiveis(params):
    rotulos = {"placa": "Placa", "q": "Busca", "modelo": "Modelo", "km_min": "KM mín.", "km_max": "KM máx.",
               "preco_max": "Preço máx.", "margem_valor_min": "Margem mín. (R$)", "margem_min": "Margem mín. (%)"}
    saida = [f"{r}: {params[c]}" for c, r in rotulos.items() if params.get(c)]
    for chave, rotulo, cls in (("marca", "Marcas", Marca), ("loja", "Lojas", Loja)):
        ids = [int(v) for v in params.getlist(chave) if str(v).isdigit()]
        nomes = list(cls.objects.filter(pk__in=ids).values_list("nome", flat=True))
        if nomes:
            saida.append(f"{rotulo}: {', '.join(nomes)}")
    return saida


#@login_required
def estoque_lista(request):
    qs = _filtrar_estoque(request.GET).order_by("marca__nome", "modelo")
    # metrica = Metrica.vigente()
    # regras = Regras.de(metrica)
    try:
        por_pagina = int(request.GET.get("per_page", TAMANHO_PADRAO))
    except ValueError:
        por_pagina = TAMANHO_PADRAO
    if por_pagina not in TAMANHOS_PAGINA:
        por_pagina = TAMANHO_PADRAO
    page = Paginator(qs, por_pagina).get_page(request.GET.get("page"))
    #for v in page:
        #v.limite_unit = calcular_desconto(v.tempo_patio, 1, regras).total
        #v.minimo_inicial = v.valor_chamada_com_desconto
        #v.margem_valor, v.margem_pct = margem_detalhe(v.minimo_inicial, v.valor_fipe)
    base = request.GET.copy()
    base.pop("page", None)
    base.pop("per_page", None)
    return render(request, "stok/estoque.html", {
        "page": page, "q": request.GET.get("q", ""),
        "status_laudos": StatusLaudo.objects.all(), "por_pagina": por_pagina, "tamanhos": TAMANHOS_PAGINA,
        "base_qs": base.urlencode(), "filtros": request.GET, "marcas": Marca.objects.all(), "lojas": Loja.objects.all(),
        "marcas_marcadas": request.GET.getlist("marca"), "lojas_marcadas": request.GET.getlist("loja"),
        "selects": [(n, rotulo, c.objects.all(), request.GET.get(n, "")) for n, rotulo, c in SELECTS]})


#@login_required
def estoque_pdf(request):
    qs = _filtrar_estoque(request.GET).order_by("marca__nome", "modelo")
    linhas = [linha_pdf(v) for v in qs]
    try:
        pdf = gerar_pdf_estoque(linhas, _filtros_legiveis(request.GET), timezone.localtime())
    except ImportError:
        messages.error(request, "Biblioteca de PDF não instalada. Execute: pip install reportlab")
        return redirect("stok:estoque")  # <-- Namespace 'stok:' corrigido
    resposta = HttpResponse(pdf, content_type="application/pdf")
    resposta["Content-Disposition"] = 'attachment; filename="estoque.pdf"'
    return resposta


#@login_required
def estoque_importar(request):
    form = ImportForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        try:
            c, a, i = services.importar_estoque(form.cleaned_data["arquivo"], form.cleaned_data["substituir"])
            messages.success(request, f"Estoque importado: {c} novos, {a} atualizados, {i} linhas ignoradas.")
            return redirect("stok:estoque")  # <-- Namespace 'stok:' adicionado
        except Exception as ex:
            messages.error(request, f"Erro na importação: {ex}")
    return _form(request, form, "Importar estoque (Excel/CSV)", "stok:estoque")


#@login_required
def veiculo_detalhe(request, pk):
    """Ficha do veículo: dados do cadastro, avaliação técnica (com a nota) e fotos/vídeos."""
    v = get_object_or_404(Veiculo.objects.select_related("marca", "categoria", "loja", "empresa", "laudo"), pk=pk)
    return render(request, "stok/veiculo_detalhe.html", {
        "v": v,
        "avaliacoes": v.avaliacoes.select_related("item"),
        "nota": v.notas.first(),
        "midias": v.midias.all(),
        "parecer": v.pareceres.first(),
    })


def _garantir_avaliacoes(veiculo):
    """Cria a linha de avaliação para cada item padrão que o veículo ainda não tem."""
    ItemAvaliacao.garantir_padrao()
    existentes = veiculo.avaliacoes.values_list("item_id", flat=True)
    AvaliacaoItem.objects.bulk_create([
        AvaliacaoItem(veiculo=veiculo, item=item)
        for item in ItemAvaliacao.objects.exclude(pk__in=list(existentes))
    ])


@login_required
def veiculo_avaliacao(request, pk):
    """Avaliação técnica por item (abre no modal). Ao salvar, recalcula a nota e volta para a ficha."""
    v = get_object_or_404(Veiculo, pk=pk)
    _garantir_avaliacoes(v)
    formset = AvaliacaoFormSet(request.POST or None, instance=v, prefix="av",
                               queryset=v.avaliacoes.select_related("item"))
    if request.method == "POST" and formset.is_valid():
        formset.save()
        services.atualizar_nota(v)
        messages.success(request, "Avaliação salva e nota técnica recalculada.")
        return redirect("stok:veiculo_detalhe", pk=v.pk)
    return render(request, "stok/avaliacao_form.html", {
        "v": v, "formset": formset, "parecer": v.pareceres.first(), "erro_ia": ""})


def _tela_laudo(request, v, erro="", precisa_upload=False):
    """Avaliação com o resultado do laudo. O formulário fica ligado ao POST: alterações não salvas continuam."""
    formset = AvaliacaoFormSet(request.POST, instance=v, prefix="av",
                               queryset=v.avaliacoes.select_related("item"))
    return render(request, "stok/avaliacao_form.html", {
        "v": v, "formset": formset, "parecer": v.pareceres.first(),
        "erro_ia": erro, "precisa_upload": precisa_upload})


@login_required
@require_POST
def veiculo_laudo_ia(request, pk):
    """Baixa (ou usa o PDF guardado) e analisa o laudo. Se o download falhar, libera o envio manual."""
    v = get_object_or_404(Veiculo, pk=pk)
    _garantir_avaliacoes(v)
    try:
        laudo_pdf.analisar_laudo(v)
        return _tela_laudo(request, v)
    except laudo_pdf.LaudoError as ex:
        return _tela_laudo(request, v, erro=str(ex), precisa_upload=ex.precisa_upload)


@login_required
@require_POST
def veiculo_laudo_upload(request, pk):
    """Recebe o PDF enviado manualmente, guarda no veículo e analisa."""
    v = get_object_or_404(Veiculo, pk=pk)
    _garantir_avaliacoes(v)
    arquivo = request.FILES.get("laudo_pdf")
    if not arquivo:
        return _tela_laudo(request, v, erro="Escolha o arquivo PDF do laudo.", precisa_upload=True)
    try:
        laudo_pdf.analisar_laudo(v, pdf_enviado=arquivo.read())
        return _tela_laudo(request, v)
    except laudo_pdf.LaudoError as ex:
        return _tela_laudo(request, v, erro=str(ex), precisa_upload=ex.precisa_upload)


@login_required
@require_POST
def veiculo_nota(request, pk):
    v = get_object_or_404(Veiculo, pk=pk)
    services.atualizar_nota(v)
    messages.success(request, "Nota técnica recalculada.")
    return redirect("stok:veiculo_detalhe", pk=v.pk)


@login_required
def veiculo_midia(request, pk):
    """Envio de foto ou vídeo (abre no modal). A câmera do celular é usada quando disponível."""
    v = get_object_or_404(Veiculo, pk=pk)
    form = MidiaForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        midia = form.save(commit=False)
        midia.veiculo = v
        midia.save()
        messages.success(request, f"Arquivo enviado ao veículo {v.placa}.")
        return redirect("stok:veiculo_detalhe", pk=v.pk)
    return render(request, "stok/midia_form.html", {"v": v, "form": form})


@login_required
@require_POST
def veiculo_midia_excluir(request, pk, midia_pk):
    midia = get_object_or_404(MidiaVeiculo, pk=midia_pk, veiculo_id=pk)
    midia.arquivo.delete(save=False)
    midia.delete()
    messages.success(request, "Arquivo removido.")
    return redirect("stok:veiculo_detalhe", pk=pk)


def veiculo_calcular(request, pk):
    """Calculadora individual: o limite é o desconto máximo da métrica vigente para este veículo (1 unidade)."""
    v = get_object_or_404(Veiculo, pk=pk)
    metrica = Metrica.vigente()
    limite = calcular_desconto(v.tempo_patio, 1, Regras.de(metrica)).total

    if request.method == "POST":
        # O cálculo é feito no navegador e nada é gravado aqui; o POST só confirma a ação.
        messages.success(request, f"Desconto aplicado ao veículo {v.placa}.")
        return redirect("stok:estoque")

    return render(request, "stok/calculadora_veiculo.html", {"v": v, "limite_desconto": limite})

PREVIA_TP = (10, 30, 31, 45, 60, 90)
PREVIA_QTD = (1, 2, 3, 5)


def _previa_descontos(metrica):
    """Desconto máximo (%) que as regras salvas produzem para alguns TPs e tamanhos de lote."""
    regras = Regras.de(metrica)
    limites = sorted({regras.limite_tp, regras.limite_tp + 1, *PREVIA_TP})
    linhas = []
    for tp in limites:
        linhas.append({
            "tp": tp,
            "valores": [calcular_desconto(tp, qtd, regras).total for qtd in PREVIA_QTD],
        })
    return linhas


def _erros_metrica(form, escalas, faixas):
    """Lista de mensagens para o topo da tela, com o nome da aba onde o problema está."""
    erros = []
    for campo, mensagens in form.errors.items():
        rotulo = form.fields[campo].label if campo in form.fields else campo
        erros += [("regras", f"{rotulo}: {m}") for m in mensagens]
    for m in escalas.non_form_errors():
        erros.append(("escalas", str(m)))
    for i, f in enumerate(escalas.forms, start=1):
        for campo, mensagens in f.errors.items():
            erros += [("escalas", f"Escala {i}: {m}") for m in mensagens]
    for m in faixas.non_form_errors():
        erros.append(("faixas", str(m)))
    for i, f in enumerate(faixas.forms, start=1):
        for campo, mensagens in f.errors.items():
            erros += [("faixas", f"Faixa {i}: {m}") for m in mensagens]
    return erros


@user_passes_test(lambda u: u.is_staff)
def metrica_nova(request):
    """Métrica do dia. Abre na prévia. Ao salvar pelo modal (AJAX), volta para a prévia com a confirmação."""
    hoje = timezone.localdate()
    metrica = Metrica.objects.filter(data=hoje).first() or Metrica.criar_para(hoje, request.user)
    form = MetricaForm(request.POST or None, instance=metrica)
    escalas = EscalaFormSet(request.POST or None, instance=metrica, prefix="esc")
    faixas = FaixaFormSet(request.POST or None, instance=metrica, prefix="fx")
    sucesso = ""
    erros = []
    if request.method == "POST":
        if form.is_valid() and escalas.is_valid() and faixas.is_valid():
            with transaction.atomic():
                m = form.save(commit=False)
                m.definido_por = request.user
                m.save()
                escalas.save()
                faixas.save()
            sucesso = "Métrica salva. Os descontos já valem para os próximos cálculos."
            if request.headers.get("x-requested-with") != "XMLHttpRequest":
                messages.success(request, sucesso)
                return redirect("stok:estoque")
            # Mesmo fluxo do modal: formulários recarregados a partir do que foi salvo.
            metrica.refresh_from_db()
            form = MetricaForm(instance=metrica)
            escalas = EscalaFormSet(instance=metrica, prefix="esc")
            faixas = FaixaFormSet(instance=metrica, prefix="fx")
        else:
            erros = _erros_metrica(form, escalas, faixas)
    return render(request, "stok/metrica_form.html", {
        "form": form,
        "escalas": escalas,
        "faixas": faixas,
        "metrica": metrica,
        "erros": erros,
        "modo": "editar" if erros else "visualizar",
        "sucesso": sucesso,
        "previa": _previa_descontos(Metrica.objects.get(pk=metrica.pk)),
        "previa_qtd": PREVIA_QTD,
    })



def _ids_selecionados(valores):
    return [int(v) for v in valores if str(v).isdigit()]


def _veiculos_do_lote(request_params):
    ids = _ids_selecionados(request_params.getlist("ids"))
    return list(Veiculo.objects.filter(pk__in=ids, ativo=True).select_related("marca", "loja", "categoria").order_by("marca__nome", "modelo"))


@login_required
def lote_simular(request):
    """Formação de lote: mostra o máximo de cada veículo para o tamanho do lote e aceita descontos."""
    veiculos = _veiculos_do_lote(request.GET)
    if not veiculos:
        messages.warning(request, "Marque ao menos um veículo no estoque para formar o lote.")
        return redirect("stok:estoque")
    pedidos = {str(v.pk): request.GET.get(f"desc_{v.pk}", "") for v in veiculos}
    metrica, regras, itens = lotes.montar_lote(veiculos)
    linhas, erros = lotes.aplicar_descontos(itens, pedidos)
    return render(request, "stok/lote.html", {
        "linhas": linhas, "erros": erros, "qtd": len(veiculos), "totais": lotes.totais(linhas),
        "metrica": metrica, "regras": regras,
        "ids": [v.pk for v in veiculos], "pedidos": pedidos,
        "tem_metrica": metrica is not None,
    })


@login_required
def proposta_nova(request):
    """Cria uma proposta a partir do lote. Funciona com ou sem cliente cadastrado."""
    origem = request.POST if request.method == "POST" else request.GET
    veiculos = _veiculos_do_lote(origem)
    if not veiculos:
        messages.warning(request, "Marque ao menos um veículo no estoque para montar a proposta.")
        return redirect("stok:estoque")
    pedidos = {str(v.pk): origem.get(f"desc_{v.pk}", "") for v in veiculos}
    metrica, regras, itens = lotes.montar_lote(veiculos)
    form = PropostaForm(request.POST or None)
    erros = []
    if request.method == "POST" and form.is_valid():
        dados = form.cleaned_data
        try:
            proposta = lotes.criar_proposta(
                veiculos, pedidos, usuario=request.user, metrica=metrica,
                cliente=dados["cliente"], cliente_nome=dados["cliente_nome"],
                validade=dados["validade"], forma_pagamento=dados["forma_pagamento"],
                observacoes=dados["observacoes"])
            messages.success(request, f"Proposta #{proposta.pk} registrada.")
            return redirect("stok:proposta_detalhe", pk=proposta.pk)
        except ValueError as ex:
            erros.append(str(ex))
    linhas, erros_desconto = lotes.aplicar_descontos(itens, pedidos)
    return render(request, "stok/proposta_nova.html", {
        "form": form, "linhas": linhas, "erros": erros + erros_desconto, "qtd": len(veiculos),
        "totais": lotes.totais(linhas), "metrica": metrica, "regras": regras,
        "ids": [v.pk for v in veiculos], "pedidos": pedidos, "tem_metrica": metrica is not None,
    })


@login_required
def proposta_lista(request):
    propostas = Proposta.objects.select_related("cliente", "metrica").prefetch_related("itens")
    status = request.GET.get("status", "")
    if status in dict(Proposta.STATUS):
        propostas = propostas.filter(status=status)
    return render(request, "stok/proposta_lista.html", {
        "propostas": propostas, "status": status, "status_opcoes": Proposta.STATUS})


@login_required
def proposta_detalhe(request, pk):
    proposta = get_object_or_404(Proposta.objects.select_related("cliente", "metrica", "criada_por"), pk=pk)
    if request.method == "POST":
        novo = request.POST.get("status", "")
        if novo in dict(Proposta.STATUS):
            proposta.status = novo
            proposta.save(update_fields=["status"])
            messages.success(request, f"Status alterado para “{proposta.get_status_display()}”.")
        else:
            messages.error(request, "Status inválido.")
        return redirect("stok:proposta_detalhe", pk=proposta.pk)
    return render(request, "stok/proposta_detalhe.html", {
        "p": proposta, "itens": proposta.itens.all(), "status_opcoes": Proposta.STATUS})


@login_required
def proposta_resultado(request, pk):
    """Registra o resultado da proposta (venda, faturamento e entrega). Abre em modal."""
    proposta = get_object_or_404(Proposta.objects.select_related("cliente"), pk=pk)
    form = ResultadoPropostaForm(request.POST or None, instance=proposta)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Resultado da proposta registrado.")
        return redirect("stok:proposta_detalhe", pk=proposta.pk)
    return render(request, "stok/proposta_resultado.html", {"p": proposta, "form": form})
