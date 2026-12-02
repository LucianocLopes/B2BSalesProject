from django.contrib import messages
from accounts.permissoes import acesso_app
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .cadencia import CADENCIA, proximo_passo
from .forms import ClienteForm, InteracaoForm
from .models import ETAPAS, Cliente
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


@acesso_app("crm")
def criar(request):
    form = ClienteForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cliente = form.save(commit=False)
        cliente.responsavel = request.user
        cliente.save()
        messages.success(request, f"Cliente “{cliente.nome}” cadastrada.")
        return redirect("crm:detalhe", pk=cliente.pk)
    return render(request, "crm/form.html", {"form": form, "titulo": "Nova cliente"})


@acesso_app("crm")
def editar(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    form = ClienteForm(request.POST or None, instance=cliente)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Cadastro atualizado.")
        return redirect("crm:detalhe", pk=cliente.pk)
    return render(request, "crm/form.html", {"form": form, "titulo": f"Editar · {cliente.nome}", "cliente": cliente})


@acesso_app("crm")
def detalhe(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    return render(request, "crm/detalhe.html", {
        "e": cliente,
        "interacoes": cliente.interacoes.select_related("usuario")[:50],
        "form": InteracaoForm(),
        "passo": proximo_passo(cliente.contatos_feitos),
        "cadencia_total": len(CADENCIA),
    })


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
