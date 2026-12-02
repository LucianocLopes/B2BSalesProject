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
from django.db.models import Case, DecimalField, ExpressionWrapper, F, When
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from .forms import AtendimentoForm, DecisorForm, EmpresaForm, ImportForm, InteracaoForm, MetricaForm, VisitaForm, EscalaFormSet, FaixaFormSet
from .models import (AnaliseIA, Atendimento, AvaliacaoItem, Categoria, Decisor, EmpresaEstoque, FotoVisita, Interacao,
                     ItemAvaliacao, ItemProposta, Loja, Marca, MidiaVeiculo, Metrica, NotaTecnica, Proposta, Resposta,
                     Roteiro, StatusLaudo, Veiculo, Empresa)
from .precificacao import Regras, calcular_desconto, preco_unitario, precificar_lote, resumo_lote
from .services import margem_detalhe
from .relatorios import gerar_pdf_estoque, linha_pdf
from .forms import AvaliacaoFormSet, MidiaForm, VeiculoObsForm, NegociacaoForm, PropostaForm


def _form(request, form, titulo, voltar, fotos=False, geo=False):
    return render(request, "crm/form.html", {"form": form, "titulo": titulo, "voltar": voltar, "fotos": fotos, "geo": geo})


@login_required
def dashboard(request):
    empresas = Empresa.objects.filter(ativo=True).prefetch_related("interacoes")
    fila = sorted([e for e in empresas if e.status_cadencia != "ok"], key=lambda e: -e.dias_sem_contato)
    return render(request, "crm/dashboard.html", {"fila": fila, "total": len(empresas), "metrica": Metrica.vigente(),
                                                  "max": settings.CRM_DIAS_MAX})


@login_required
def empresa_lista(request):
    q = request.GET.get("q", "")
    qs = Empresa.objects.prefetch_related("interacoes")
    if q:
        qs = qs.filter(Q(razao_social__icontains=q) | Q(nome_fantasia__icontains=q) | Q(cnpj__icontains=q) | Q(cidade__icontains=q))
    return render(request, "crm/empresa_lista.html", {"empresas": qs, "q": q})


@login_required
def empresa_form(request, pk=None):
    obj = get_object_or_404(Empresa, pk=pk) if pk else None
    form = EmpresaForm(request.POST or None, instance=obj)
    if form.is_valid():
        e = form.save()
        return redirect("empresa_detalhe", e.pk)
    return _form(request, form, "Editar empresa" if obj else "Nova empresa", "empresa_lista")


@login_required
def empresa_detalhe(request, pk):
    e = get_object_or_404(Empresa.objects.prefetch_related("interacoes", "decisores", "visitas__fotos", "analises",
                                                             "atendimentos__respostas", "atendimentos__roteiro"), pk=pk)
    return render(request, "crm/empresa_detalhe.html", {"e": e, "analise": e.analises.first(),
        "prox_lig": services.proximo_roteiro(e, "ligacao"), "prox_vis": services.proximo_roteiro(e, "visita")})


@login_required
def decisor_form(request, empresa_id, pk=None):
    e = get_object_or_404(Empresa, pk=empresa_id)
    obj = get_object_or_404(Decisor, pk=pk, empresa=e) if pk else None
    form = DecisorForm(request.POST or None, instance=obj)
    if form.is_valid():
        d = form.save(commit=False)
        d.empresa = e
        d.save()
        return redirect("empresa_detalhe", e.pk)
    return _form(request, form, f"Decisor — {e}", "empresa_lista")


@login_required
def interacao_nova(request, empresa_id):
    e = get_object_or_404(Empresa, pk=empresa_id)
    form = InteracaoForm(request.POST or None, empresa=e)
    if form.is_valid():
        i = form.save(commit=False)
        i.empresa, i.usuario = e, request.user
        i.save()
        messages.success(request, "Interação registrada.")
        return redirect("empresa_detalhe", e.pk)
    return _form(request, form, f"Registrar contato — {e}", "empresa_lista")


@login_required
def visita_nova(request, empresa_id):
    e = get_object_or_404(Empresa, pk=empresa_id)
    form = VisitaForm(request.POST or None, empresa=e)
    if form.is_valid():
        v = form.save(commit=False)
        v.empresa, v.usuario = e, request.user
        if v.latitude is not None and v.longitude is not None and not (-90 <= v.latitude <= 90 and -180 <= v.longitude <= 180):
            v.latitude = v.longitude = None
        v.interacao = Interacao.objects.create(
            empresa=e, decisor=v.decisor, tipo="visita", resumo=v.resumo or "Visita presencial",
            resposta_cliente=v.necessidades, proximo_contato=v.proximo_contato, usuario=request.user)
        v.save()
        for f in request.FILES.getlist("fotos"):
            if f.content_type.startswith("image/"):
                FotoVisita.objects.create(visita=v, imagem=f)
        messages.success(request, "Visita registrada.")
        return redirect("empresa_detalhe", e.pk)
    return _form(request, form, f"Registrar visita — {e}", "empresa_lista", fotos=True, geo=True)


@login_required
def empresa_analisar(request, pk):
    e = get_object_or_404(Empresa, pk=pk)
    if request.method == "POST":
        texto, fonte = services.analisar_empresa(e)
        AnaliseIA.objects.create(empresa=e, texto=texto, fonte=fonte)
    return redirect("empresa_detalhe", pk)


SELECTS = [("empresa", "Empresa", EmpresaEstoque), ("categoria", "Categoria", Categoria),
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
    qs = qs.annotate(
        margem_valor=com_fipe(F("valor_fipe") - F("valor_chamada_com_desconto")),
        margem_pct=com_fipe(ExpressionWrapper((F("valor_fipe") - F("valor_chamada_com_desconto")) * 100 / F("valor_fipe"),
                                              output_field=decimal)))
    placa = params.get("placa", "").strip()
    if placa:
        qs = qs.filter(placa__icontains=placa)
    q = params.get("q", "").strip()  # busca geral (placa, modelo ou marca), mantida para compatibilidade
    if q:
        qs = qs.filter(Q(placa__icontains=q) | Q(modelo__icontains=q) | Q(marca__nome__icontains=q))
    for nome in ("empresa", "categoria", "marca", "loja"):
        valor = params.get(nome, "")
        if valor.isdigit():
            qs = qs.filter(**{f"{nome}_id": int(valor)})
    modelo = params.get("modelo", "").strip()
    if modelo:
        qs = qs.filter(modelo__icontains=modelo)
    cor = params.get("cor", "").strip()
    if cor:
        qs = qs.filter(cor__icontains=cor)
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
    rotulos = {"placa": "Placa", "q": "Busca", "modelo": "Modelo", "cor": "Cor", "km_min": "KM mín.", "km_max": "KM máx.",
               "preco_max": "Preço máx.", "margem_valor_min": "Margem mín. (R$)", "margem_min": "Margem mín. (%)"}
    saida = [f"{r}: {params[c]}" for c, r in rotulos.items() if params.get(c)]
    for nome, rotulo, cls in SELECTS:
        if params.get(nome, "").isdigit():
            obj = cls.objects.filter(pk=int(params[nome])).first()
            if obj:
                saida.append(f"{rotulo}: {obj.nome}")
    return saida


@login_required
def estoque_lista(request):
    qs = _filtrar_estoque(request.GET).order_by("marca__nome", "modelo")
    metrica = Metrica.vigente()
    regras = Regras.de(metrica)
    try:
        por_pagina = int(request.GET.get("per_page", TAMANHO_PADRAO))
    except ValueError:
        por_pagina = TAMANHO_PADRAO
    if por_pagina not in TAMANHOS_PAGINA:
        por_pagina = TAMANHO_PADRAO
    page = Paginator(qs, por_pagina).get_page(request.GET.get("page"))
    for v in page:
        v.limite_unit = calcular_desconto(v.tempo_patio, 1, regras).total
        v.minimo_inicial = v.valor_chamada_com_desconto
        v.margem_valor, v.margem_pct = margem_detalhe(v.minimo_inicial, v.valor_fipe)
    base = request.GET.copy()
    base.pop("page", None)
    base.pop("per_page", None)
    return render(request, "crm/estoque.html", {
        "page": page, "q": request.GET.get("q", ""), "metrica": metrica, "regras": regras,
        "status_laudos": StatusLaudo.objects.all(), "por_pagina": por_pagina, "tamanhos": TAMANHOS_PAGINA,
        "base_qs": base.urlencode(), "filtros": request.GET, "marcas": Marca.objects.all(), "lojas": Loja.objects.all(),
        "selects": [(n, rotulo, c.objects.all(), request.GET.get(n, "")) for n, rotulo, c in SELECTS]})


@login_required
def estoque_pdf(request):
    qs = _filtrar_estoque(request.GET).order_by("marca__nome", "modelo")
    linhas = [linha_pdf(v) for v in qs]
    try:
        pdf = gerar_pdf_estoque(linhas, _filtros_legiveis(request.GET), timezone.localtime())
    except ImportError:
        messages.error(request, "Biblioteca de PDF não instalada. Execute: pip install reportlab")
        return redirect("estoque")
    resposta = HttpResponse(pdf, content_type="application/pdf")
    resposta["Content-Disposition"] = 'attachment; filename="estoque.pdf"'
    return resposta


@login_required
@require_POST
def estoque_calcular(request):
    """Recalcula limites e preços conforme os descontos digitados. O conjunto enviado define o tamanho do lote."""
    try:
        corpo = json.loads(request.body or b"{}")
        itens = corpo["itens"]
        pares_pedidos = [(int(i["id"]), i.get("desconto", "0")) for i in itens]
    except (ValueError, KeyError, TypeError, AttributeError):
        return JsonResponse({"erro": "Requisição inválida."}, status=400)
    veiculos = {x.pk: x for x in Veiculo.objects.filter(pk__in=[p for p, _ in pares_pedidos], ativo=True)}
    pares = [(veiculos[p], d) for p, d in pares_pedidos if p in veiculos]
    regras = Regras.de(Metrica.vigente())
    return JsonResponse(services.simular_valores(pares, regras))


@login_required
def lote_simular(request):
    ids = [int(i) for i in request.GET.getlist("ids") if i.isdigit()]
    veiculos = list(Veiculo.objects.filter(pk__in=ids, ativo=True).select_related("marca"))
    if not veiculos:
        messages.warning(request, "Selecione ao menos um veículo para simular o lote.")
        return redirect("estoque")
    metrica = Metrica.vigente()
    regras = Regras.de(metrica)
    itens = precificar_lote(veiculos, regras)
    return render(request, "crm/lote.html", {"itens": itens, "qtd": len(itens), "totais": resumo_lote(itens),
                                             "metrica": metrica, "regras": regras})


@login_required
def estoque_importar(request):
    form = ImportForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        try:
            c, a, i = services.importar_estoque(form.cleaned_data["arquivo"], form.cleaned_data["substituir"])
            messages.success(request, f"Estoque importado: {c} novos, {a} atualizados, {i} linhas ignoradas.")
            return redirect("estoque")
        except Exception as ex:
            messages.error(request, f"Erro na importação: {ex}")
    return _form(request, form, "Importar estoque (Excel/CSV)", "estoque")


@user_passes_test(lambda u: u.is_staff)
def metrica_nova(request):
    """Métrica do dia: na primeira abertura do dia, copia as regras da métrica vigente (ou o padrão)."""
    metrica = Metrica.objects.filter(data=timezone.localdate()).first() or Metrica.criar_para(timezone.localdate(), request.user)
    form = MetricaForm(request.POST or None, instance=metrica)
    escalas = EscalaFormSet(request.POST or None, instance=metrica, prefix="esc")
    faixas = FaixaFormSet(request.POST or None, instance=metrica, prefix="fx")
    if request.method == "POST" and form.is_valid() and escalas.is_valid() and faixas.is_valid():
        with transaction.atomic():
            m = form.save(commit=False)
            m.definido_por = request.user
            m.save()
            escalas.save()
            faixas.save()
        messages.success(request, "Métrica salva.")
        return redirect("estoque")
    return render(request, "crm/metrica_form.html", {"form": form, "escalas": escalas, "faixas": faixas, "metrica": metrica})


@login_required
def atendimento_novo(request, empresa_id):
    e = get_object_or_404(Empresa, pk=empresa_id)
    canal = request.GET.get("canal", "ligacao")
    canal = canal if canal in ("ligacao", "visita") else "ligacao"
    rid = request.GET.get("roteiro")
    roteiro = get_object_or_404(Roteiro, pk=rid, ativo=True) if rid else services.proximo_roteiro(e, canal)
    if not roteiro:
        messages.error(request, "Nenhum roteiro cadastrado. Rode `python manage.py seed_roteiros` ou cadastre no /admin.")
        return redirect("empresa_detalhe", e.pk)
    form = AtendimentoForm(request.POST or None, empresa=e, roteiro=roteiro)
    if form.is_valid():
        cd = form.cleaned_data
        respostas = [(p, cd.get(f"p_{p.pk}") or "") for p in form.perguntas]
        qa = "; ".join(f"{p.texto}: {v}" for p, v in respostas if v)
        with transaction.atomic():
            i = Interacao.objects.create(
                empresa=e, decisor=cd["decisor"], tipo=canal, resumo=cd["observacoes"] or f"Roteiro: {roteiro}",
                resposta_cliente=qa, proximo_contato=cd["proximo_contato"], usuario=request.user)
            a = Atendimento.objects.create(empresa=e, roteiro=roteiro, interacao=i, decisor=cd["decisor"], canal=canal,
                                           observacoes=cd["observacoes"], usuario=request.user)
            Resposta.objects.bulk_create([Resposta(atendimento=a, pergunta=p, pergunta_texto=p.texto, valor=v)
                                          for p, v in respostas])
        messages.success(request, f"Roteiro '{roteiro.nome}' registrado.")
        return redirect("empresa_detalhe", e.pk)
    return render(request, "crm/atendimento_form.html", {"form": form, "roteiro": roteiro, "empresa": e, "canal": canal})


@login_required
def veiculo_detalhe(request, pk):
    v = get_object_or_404(Veiculo.objects.select_related("marca", "categoria", "loja", "empresa"), pk=pk)
    metrica = Metrica.vigente()
    regras = Regras.de(metrica)
    item = preco_unitario(v, regras)
    limite = services.limite_para_veiculo(v, metrica)
    return render(request, "crm/veiculo_detalhe.html", {
        "v": v, "item": item, "limite": limite, "metrica": metrica, "regras": regras,
        "midias": v.midias.all(), "nota": v.notas.first(), "avaliacoes": v.avaliacoes.select_related("item"),
        "propostas": v.itens_proposta.select_related("proposta__empresa")[:10]})


@login_required
def veiculo_avaliacao(request, pk):
    v = get_object_or_404(Veiculo, pk=pk)
    if not v.avaliacoes.exists():
        ItemAvaliacao.objects.exists() or ItemAvaliacao.objects.bulk_create(
            [ItemAvaliacao(nome=n, grupo=g, ordem=i) for i, (g, n) in enumerate(ItemAvaliacao.ITENS_PADRAO)])
        AvaliacaoItem.objects.bulk_create([AvaliacaoItem(veiculo=v, item=i) for i in ItemAvaliacao.objects.all()])
    formset = AvaliacaoFormSet(request.POST or None, instance=v, prefix="av")
    obs = VeiculoObsForm(request.POST or None, instance=v, prefix="obs")
    if request.method == "POST" and formset.is_valid() and obs.is_valid():
        formset.save()
        obs.save()
        services.atualizar_nota(v)
        messages.success(request, "Avaliação salva e nota técnica recalculada.")
        return redirect("veiculo_detalhe", v.pk)
    return render(request, "crm/veiculo_avaliacao.html", {"v": v, "formset": formset, "obs": obs})


@login_required
def veiculo_midia(request, pk):
    v = get_object_or_404(Veiculo, pk=pk)
    form = MidiaForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        m = form.save(commit=False)
        m.veiculo = v
        m.full_clean()
        m.save()
        messages.success(request, "Arquivo adicionado.")
        return redirect("veiculo_detalhe", v.pk)
    return render(request, "crm/form.html", {"form": form, "titulo": f"Fotos e vídeos — {v}", "voltar": "estoque", "fotos": False})


@login_required
def veiculo_midia_excluir(request, pk, midia_pk):
    m = get_object_or_404(MidiaVeiculo, pk=midia_pk, veiculo_id=pk)
    if request.method == "POST":
        m.arquivo.delete(save=False)
        m.delete()
        messages.success(request, "Arquivo removido.")
    return redirect("veiculo_detalhe", pk)


@login_required
def avaliacao_gerar_nota(request, pk):
    v = get_object_or_404(Veiculo, pk=pk)
    if request.method == "POST":
        services.atualizar_nota(v)
        messages.success(request, "Nota técnica recalculada.")
    return redirect("veiculo_detalhe", pk)


@login_required
def proposta_nova(request, empresa_id):
    e = get_object_or_404(Empresa, pk=empresa_id)
    ids = [int(i) for i in (request.POST if request.method == "POST" else request.GET).getlist("ids") if i.isdigit()]
    veiculos = list(Veiculo.objects.filter(pk__in=ids, ativo=True).select_related("marca"))
    if not veiculos:
        messages.warning(request, "Selecione os veículos no estoque para montar a proposta.")
        return redirect("estoque")
    form = PropostaForm(request.POST or None, empresa=e)
    if request.method == "POST" and form.is_valid():
        descontos = {}
        for v in veiculos:
            raw = request.POST.get(f"desc_{v.pk}", "").replace(",", ".").strip()
            if raw:
                descontos[v.pk] = raw
        try:
            p = services.criar_proposta(e, veiculos, request.user, decisor=form.cleaned_data["decisor"], descontos=descontos,
                                        validade=form.cleaned_data["validade"],
                                        forma_pagamento=form.cleaned_data["forma_pagamento"],
                                        condicoes=form.cleaned_data["condicoes"])
            messages.success(request, f"Proposta #{p.pk} registrada.")
            return redirect("proposta_detalhe", p.pk)
        except ValueError as ex:
            messages.error(request, str(ex))
    regras = Regras.de(Metrica.vigente())
    itens = precificar_lote(veiculos, regras)  # o lote da proposta define o máximo de cada veículo
    linhas = [(it, it.desconto.total) for it in itens]
    tabela = sum((it.preco_tabela for it in itens), Decimal("0"))
    return render(request, "crm/proposta_nova.html", {"form": form, "empresa": e, "linhas": linhas,
                                                      "totais": {"total_tabela": tabela, "total_final": tabela},
                                                      "metrica": Metrica.vigente(), "regras": regras, "ids": ids})


@login_required
def proposta_lista(request):
    propostas = Proposta.objects.select_related("empresa", "metrica").prefetch_related("itens")
    q = request.GET.get("status", "")
    if q:
        propostas = propostas.filter(status=q)
    return render(request, "crm/proposta_lista.html", {"propostas": propostas, "status": q, "status_opcoes": Proposta.STATUS})


@login_required
def proposta_detalhe(request, pk):
    p = get_object_or_404(Proposta.objects.select_related("empresa", "metrica", "decisor"), pk=pk)
    itens = p.itens.select_related("veiculo").prefetch_related("historico")
    if request.method == "POST" and request.POST.get("acao") == "status":
        novo = request.POST.get("status")
        if novo in dict(Proposta.STATUS):
            p.status = novo
            p.save(update_fields=["status"])
            messages.success(request, "Status atualizado.")
        return redirect("proposta_detalhe", p.pk)
    return render(request, "crm/proposta_detalhe.html", {"p": p, "itens": itens, "status_opcoes": Proposta.STATUS,
                                                        "totais": {"tabela": sum((i.valor_tabela for i in itens), Decimal("0")),
                                                                   "final": sum((i.preco_final for i in itens), Decimal("0"))}})


@login_required
def item_negociar(request, pk, item_pk):
    item = get_object_or_404(ItemProposta.objects.select_related("proposta", "veiculo"), pk=item_pk, proposta_id=pk)
    limite = services.limite_para_veiculo(item.veiculo, item.proposta.metrica)
    form = NegociacaoForm(request.POST or None, initial={"percentual": item.desconto_aplicado})
    if request.method == "POST" and form.is_valid():
        try:
            services.negociar_item(item, form.cleaned_data["percentual"], request.user, form.cleaned_data["motivo"])
            messages.success(request, f"Desconto de {item.placa} ajustado para {item.desconto_aplicado}%.")
            return redirect("proposta_detalhe", pk)
        except ValueError as ex:
            messages.error(request, str(ex))
    return render(request, "crm/item_negociar.html", {"item": item, "limite": limite, "form": form, "p": item.proposta})


@login_required
def proposta_escolher(request):
    """Passo 1 da proposta: escolher o cliente. Mantém os veículos marcados no estoque."""
    ids = [i for i in request.GET.getlist("ids") if i.isdigit()]
    if not ids:
        messages.warning(request, "Marque os veículos no estoque antes de montar a proposta.")
        return redirect("estoque")
    clientes = Empresa.objects.filter(ativo=True)
    return render(request, "crm/proposta_escolher.html", {"clientes": clientes, "ids": ids})
