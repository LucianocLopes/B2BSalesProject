from django.contrib import messages
from django.http import JsonResponse
from django.urls import reverse
from accounts.permissoes import acesso_app
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .forms import ClienteForm
from .models import Cliente


from .cadencia import CADENCIA, proximo_passo
from .forms import ClienteDocumentoForm, ClienteForm, ContatoDecisorForm, InteracaoForm, SocioForm
from .models import ETAPAS, Cliente, ClienteDocumento, ContatoDecisor, Socio
from .rotina import ROTINA, total_minutos


@acesso_app("crm")
def lista(request):
    clientes = Cliente.objects.all()
    etapa = request.GET.get("etapa", "")
    q = request.GET.get("q", "").strip()
    if etapa in dict(ETAPAS):
        clientes = clientes.filter(etapa=etapa)
    if q:
        clientes = clientes.filter(Q(nome__icontains=q) | Q(regiao__icontains=q) | Q(comprador__icontains=q))
    contagem = {codigo: Cliente.objects.filter(etapa=codigo).count() for codigo, _ in ETAPAS}
    indicadores = [
        ("Prospectados", Cliente.objects.count()),
        ("Listas enviadas", contagem["lista_enviada"]),
        ("Em follow-up", contagem["follow_up"]),
        ("Leads quentes", contagem["lead_quente"]),
        ("Compradores ativos", contagem["comprador_ativo"]),
        ("WhatsApp salvo", Cliente.objects.filter(status_whatsapp="salvo").count()),
    ]
    return render(request, "crm/lista.html", {
        "clientes": clientes, "indicadores": indicadores, "etapas": ETAPAS,
        "etapa": etapa, "q": q})


# @acesso_app("crm")
# def criar(request):
#     form = ClienteForm(request.POST or None)
#     if request.method == "POST" and form.is_valid():
#         cliente = form.save(commit=False)
#         cliente.responsavel = request.user
#         cliente.save()
#         messages.success(request, f"Cliente “{cliente.nome}” cadastrada.")
#         return redirect("crm:detalhe", pk=cliente.pk)
#     return render(request, "crm/form.html", {"form": form, "titulo": "Nova cliente"})


# @acesso_app("crm")
# def editar(request, pk):
#     cliente = get_object_or_404(Cliente, pk=pk)
#     form = ClienteForm(request.POST or None, instance=cliente)
#     if request.method == "POST" and form.is_valid():
#         form.save()
#         messages.success(request, "Cadastro atualizado.")
#         return redirect("crm:detalhe", pk=cliente.pk)
#     return render(request, "crm/form.html", {"form": form, "titulo": f"Editar · {cliente.nome}", "cliente": cliente})


# @acesso_app("crm")
# def detalhe(request, pk):
#     cliente = get_object_or_404(Cliente, pk=pk)
#     return render(request, "crm/detalhe.html", {
#         "e": cliente,
#         "interacoes": cliente.interacoes.select_related("usuario")[:50],
#         "form": InteracaoForm(),
#         "passo": proximo_passo(cliente.contatos_feitos),
#         "cadencia_total": len(CADENCIA),
#         "socios": cliente.socios.all(),
#         "decisores": cliente.decisores.all(),
#         "participacao": _participacao(cliente),
#         "documentos": cliente.documentos.all(),
#         "propostas": _propostas_do_cliente(cliente),
#     })



@acesso_app("crm")
def detalhe(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    return render(request, "crm/detalhe.html", {
        "e": cliente,
        "interacoes": cliente.interacoes.select_related("usuario")[:50],
        "form": InteracaoForm(),
        "passo": proximo_passo(cliente.contatos_feitos),
        "cadencia_total": len(CADENCIA),
        "socios": cliente.socios.all(),
        "decisores": cliente.decisores.all(),
        "participacao": _participacao(cliente),
        "documentos": cliente.documentos.all(),
        "propostas": _propostas_do_cliente(cliente),
    })


def _participacao(cliente):
    """Soma das participações dos administradores e o alerta: passou de 100% ou ficou abaixo."""
    from decimal import Decimal
    total = sum((s.porcentagem_empresa for s in cliente.socios.filter(administrador=True)), Decimal("0"))
    if total > 100:
        alerta, nivel = f"A soma das participações ({total}%) passa de 100%. Corrija os percentuais.", "erro"
    elif total < 100 and cliente.socios.filter(administrador=True).exists():
        alerta, nivel = f"A soma das participações é {total}%. Confira se faltam sócios ou administradores.", "aviso"
    else:
        alerta, nivel = "", "ok"
    return {"total": total, "alerta": alerta, "nivel": nivel}


def _propostas_do_cliente(cliente):
    """Propostas do cliente com o resultado: venda (êxito), em aberto ou sem êxito, e totais."""
    from stok.models import Proposta
    propostas = []
    for p in Proposta.objects.filter(cliente=cliente).order_by("-criada_em"):
        if p.status == "aceita" and (p.faturamento_realizado or 0) > 0:
            resultado = "exito"
        elif p.status in ("recusada", "cancelada"):
            resultado = "sem_exito"
        elif p.status == "aceita":
            resultado = "venda_andamento"
        else:
            resultado = "em_aberto"
        propostas.append({"obj": p, "resultado": resultado})
    return propostas


def _resumo_propostas(propostas):
    return {
        "total": len(propostas),
        "exito": sum(1 for p in propostas if p["resultado"] == "exito"),
        "sem_exito": sum(1 for p in propostas if p["resultado"] == "sem_exito"),
        "faturado": sum((p["obj"].faturamento_realizado or 0) for p in propostas),
    }


@acesso_app("crm")
@require_POST
def registrar_interacao(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    form = InteracaoForm(request.POST)
    if form.is_valid():
        interacao = form.save(commit=False)
        interacao.cliente = cliente
        interacao.usuario = request.user
        interacao.save()
        cliente.data_ultimo_contato = timezone.localdate()
        proxima = form.cleaned_data.get("proxima_acao", "").strip()
        if proxima:
            cliente.proxima_acao = proxima
        cliente.save(update_fields=["data_ultimo_contato", "proxima_acao"])
        messages.success(request, "Contato registrado.")
    else:
        messages.error(request, "Confira os campos do contato: " + "; ".join(
            m for lista_m in form.errors.values() for m in lista_m))
    return redirect("crm:detalhe", pk=cliente.pk)


@acesso_app("crm")
def cadencia(request):
    return render(request, "crm/cadencia.html", {"passos": CADENCIA})


@acesso_app("crm")
def rotina(request):
    return render(request, "crm/rotina.html", {"blocos": ROTINA, "total": total_minutos()})


def _fragmento(request, cliente, formulario, titulo, template="crm/fragmento_form.html"):
    return render(request, template, {"cliente": cliente, "form": formulario, "titulo": titulo})


@acesso_app("crm")
def socio_novo(request, cliente_pk):
    cliente = get_object_or_404(Cliente, pk=cliente_pk)
    form = SocioForm(request.POST or None, cliente=cliente)
    if request.method == "POST" and form.is_valid():
        socio = form.save(commit=False)
        socio.cliente = cliente
        socio.save()
        messages.success(request, f"{socio.nome} incluído em {cliente.nome}.")
        return redirect("crm:detalhe", pk=cliente.pk)
    return _fragmento(request, cliente, form, "Novo sócio / representante")


@acesso_app("crm")
def socio_editar(request, pk):
    socio = get_object_or_404(Socio, pk=pk)
    form = SocioForm(request.POST or None, instance=socio, cliente=socio.cliente)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Dados do sócio atualizados.")
        return redirect("crm:detalhe", pk=socio.cliente_id)
    return _fragmento(request, socio.cliente, form, f"Editar · {socio.nome}")


@acesso_app("crm")
@require_POST
def socio_excluir(request, pk):
    socio = get_object_or_404(Socio, pk=pk)
    cliente_pk = socio.cliente_id
    socio.delete()
    messages.success(request, "Sócio removido.")
    return redirect("crm:detalhe", pk=cliente_pk)


@acesso_app("crm")
def documento_novo(request, cliente_pk):
    cliente = get_object_or_404(Cliente, pk=cliente_pk)
    form = ClienteDocumentoForm(request.POST or None, request.FILES or None, cliente=cliente)
    if request.method == "POST" and form.is_valid():
        documento = form.save(commit=False)
        documento.cliente = cliente
        documento.save()
        messages.success(request, "Documento anexado.")
        return redirect("crm:detalhe", pk=cliente.pk)
    return _fragmento(request, cliente, form, "Anexar documento", template="crm/fragmento_documento.html")


@acesso_app("crm")
@require_POST
def documento_excluir(request, pk):
    documento = get_object_or_404(ClienteDocumento, pk=pk)
    cliente_pk = documento.cliente_id
    documento.arquivo.delete(save=False)
    documento.delete()
    messages.success(request, "Documento removido.")
    return redirect("crm:detalhe", pk=cliente_pk)


@acesso_app("crm")
def decisor_novo(request, cliente_pk):
    cliente = get_object_or_404(Cliente, pk=cliente_pk)
    form = ContatoDecisorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        decisor = form.save(commit=False)
        decisor.cliente = cliente
        decisor.save()
        messages.success(request, f"{decisor.nome} incluído como decisor.")
        return redirect("crm:detalhe", pk=cliente.pk)
    return _fragmento(request, cliente, form, "Novo contato decisor")


@acesso_app("crm")
def decisor_editar(request, pk):
    decisor = get_object_or_404(ContatoDecisor, pk=pk)
    form = ContatoDecisorForm(request.POST or None, instance=decisor)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Contato decisor atualizado.")
        return redirect("crm:detalhe", pk=decisor.cliente_id)
    return _fragmento(request, decisor.cliente, form, f"Editar · {decisor.nome}")


@acesso_app("crm")
@require_POST
def decisor_excluir(request, pk):
    decisor = get_object_or_404(ContatoDecisor, pk=pk)
    cliente_pk = decisor.cliente_id
    decisor.delete()
    messages.success(request, "Contato decisor removido.")
    return redirect("crm:detalhe", pk=cliente_pk)



@acesso_app("crm")
def cliente_form_modal(request, pk=None):
    cliente = get_object_or_404(Cliente, pk=pk) if pk else None
    form = ClienteForm(request.POST or None, instance=cliente)

    if request.method == "POST" and form.is_valid():
        cliente = form.save(commit=False)
        if cliente.pk is None:
            cliente.responsavel = request.user
        cliente.save()
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"ok": True, "redirect_url": reverse("crm:cliente_detalhe", args=[cliente.pk])})
        return redirect("crm:detalhe", pk=cliente.pk)

    contexto = {
        "form": form,
        "cliente": cliente,
        "titulo": "Editar cliente" if cliente else "Novo cliente",
        "form_action": request.path,
        "modal_uid": f"cliente-{pk or 'novo'}",
    }

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return render(request, "crm/_cliente_form_abas_modal.html", contexto)

    return render(request, "crm/cliente_form_abas.html", contexto)


@acesso_app("crm")
def cliente_lista(request):
    clientes = Cliente.objects.order_by("-id")
    return render(
        request,
        "crm/cliente_lista.html",
        {
            "titulo": "Clientes CRM",
            "clientes": clientes,
        },
    )


@acesso_app("crm")
def cliente_detalhe(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    return render(
        request,
        "crm/cliente_detalhe.html",
        {
            "titulo": cliente.nome_fantasia or cliente.razao_social,
            "cliente": cliente,
        },
    )


@acesso_app("crm")
def cliente_form(request, pk=None):
    cliente = get_object_or_404(Cliente, pk=pk) if pk else None
    form = ClienteForm(request.POST or None, instance=cliente)

    if request.method == "POST":
        if form.is_valid():
            cliente = form.save(commit=False)
            if cliente.pk is None:
                cliente.responsavel = request.user
            cliente.save()
            acao = "atualizado" if pk else "cadastrado"
            messages.success(request, f"Cliente {acao} com sucesso.")
            return redirect("crm:detalhe", pk=cliente.pk)
        messages.error(request, "Verifique os campos destacados antes de salvar.")

    return render(
        request,
        "crm/form.html",
        {
            "titulo": "Editar cliente" if cliente else "Novo cliente",
            "form": form,
            "cliente": cliente,
        },
    )