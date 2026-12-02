import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from .forms import PreferenciaForm
from .models import PreferenciaUsuario


@login_required
@require_GET
def tela_preferencias(request):
    pref, _ = PreferenciaUsuario.objects.get_or_create(usuario=request.user)
    return render(request, "configuracoes/preferencias.html", {"form": PreferenciaForm(instance=pref)})


@login_required
@require_POST
def salvar_preferencias(request):
    """Salva preferências por AJAX. Aceita envio parcial: campos não enviados mantêm o valor atual."""
    try:
        dados = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"erro": "Dados inválidos."}, status=400)
    if not isinstance(dados, dict):
        return JsonResponse({"erro": "Dados inválidos."}, status=400)
    pref, _ = PreferenciaUsuario.objects.get_or_create(usuario=request.user)
    campos = PreferenciaForm(instance=pref).initial
    campos.update({k: v for k, v in dados.items() if k in PreferenciaForm.Meta.fields})
    form = PreferenciaForm(campos, instance=pref)
    if not form.is_valid():
        primeiro = next(iter(form.errors.values()))[0]
        return JsonResponse({"erro": str(primeiro)}, status=400)
    form.save()
    return JsonResponse({"mensagem": "Preferências salvas.", "tema": pref.tema})
