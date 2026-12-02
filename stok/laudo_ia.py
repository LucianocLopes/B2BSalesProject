"""Análise do laudo (PDF) do veículo pela IA. A IA sugere; quem aplica é o avaliador, ao salvar.

Fluxo: baixar o PDF do link do laudo (HTTPS, tempo e tamanho limitados), enviar o arquivo à IA
e receber um parecer e sugestões por item, no formato JSON. Respostas fora do formato são recusadas.
"""
import base64
import json
import urllib.error
import urllib.request
from decimal import Decimal, InvalidOperation

from django.conf import settings

from .models import ItemAvaliacao, ParecerLaudo

TAMANHO_MAXIMO = 15 * 1024 * 1024  # 15 MB
TIMEOUT = 20  # segundos
ESTADOS = ("bom", "regular", "ruim")


class LaudoError(Exception):
    """Motivo claro para mostrar ao usuário (sem laudo, IA não configurada, PDF inválido...)."""


def baixar_pdf(url):
    if not url or not url.lower().startswith("https://"):
        raise LaudoError("O link do laudo precisa começar com https://.")
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as resposta:
            tipo = (resposta.headers.get("Content-Type") or "").lower()
            tamanho = resposta.headers.get("Content-Length")
            if tamanho and int(tamanho) > TAMANHO_MAXIMO:
                raise LaudoError("O PDF do laudo é grande demais (limite de 15 MB).")
            dados = resposta.read(TAMANHO_MAXIMO + 1)
    except (urllib.error.URLError, TimeoutError, ValueError) as erro:
        raise LaudoError(f"Não foi possível baixar o laudo: {erro}.")
    if len(dados) > TAMANHO_MAXIMO:
        raise LaudoError("O PDF do laudo é grande demais (limite de 15 MB).")
    if not dados.startswith(b"%PDF") and "pdf" not in tipo:
        raise LaudoError("O link não entregou um PDF.")
    return dados


def _extrair_json(texto):
    t = (texto or "").strip()
    if t.startswith("```"):
        t = t.strip("`").strip()
        if t.lower().startswith("json"):
            t = t[4:]
    inicio, fim = t.find("{"), t.rfind("}")
    if inicio < 0 or fim <= inicio:
        raise LaudoError("A IA não devolveu o parecer no formato esperado. Tente novamente.")
    try:
        return json.loads(t[inicio:fim + 1])
    except json.JSONDecodeError:
        raise LaudoError("A IA devolveu um parecer que não pôde ser lido. Tente novamente.")


def normalizar(dados, nomes_itens):
    """Valida a resposta: descarta itens desconhecidos e estados inválidos; limita a nota entre 0 e 10."""
    por_nome = {n.lower(): n for n in nomes_itens}
    itens = []
    for it in dados.get("itens") or []:
        if not isinstance(it, dict):
            continue
        nome = por_nome.get(str(it.get("item", "")).strip().lower())
        estado = str(it.get("estado", "")).strip().lower()
        if nome and estado in ESTADOS:
            itens.append({"item": nome, "estado": estado, "observacao": str(it.get("observacao", ""))[:300]})
    nota = None
    try:
        nota = Decimal(str(dados.get("nota_sugerida"))).quantize(Decimal("0.1"))
        nota = min(max(nota, Decimal("0")), Decimal("10"))
    except (InvalidOperation, TypeError, ValueError):
        nota = None
    pontos = [str(p)[:200] for p in (dados.get("pontos_de_atencao") or []) if str(p).strip()][:10]
    return {"parecer": str(dados.get("parecer", "")).strip()[:4000], "itens": itens,
            "nota_sugerida": nota, "pontos": pontos}


PROMPT = (
    "Você é avaliador técnico de veículos usados para revenda. Leia o laudo em PDF anexado e responda "
    "SOMENTE com um objeto JSON, sem texto fora dele, neste formato:\n"
    '{"parecer": "resumo técnico em até 6 frases", '
    '"itens": [{"item": "nome exato da lista", "estado": "bom|regular|ruim", "observacao": "curta"}], '
    '"nota_sugerida": número de 0 a 10, "pontos_de_atencao": ["..."]}\n'
    "Use somente os itens desta lista (nomes exatos) e só inclua os que o laudo cita: {itens}.\n"
    "Se o laudo não trouxer informação suficiente, diga isso no parecer e não invente estados."
)


def analisar_laudo(veiculo):
    """Baixa o laudo, pede a análise à IA e grava o parecer. Retorna o ParecerLaudo ou levanta LaudoError."""
    chave = getattr(settings, "ANTHROPIC_API_KEY", "")
    if not chave:
        raise LaudoError("A IA não está configurada (ANTHROPIC_API_KEY). Você pode preencher a avaliação manualmente.")
    if not veiculo.laudo_link:
        raise LaudoError("Este veículo não tem link de laudo cadastrado.")

    pdf = baixar_pdf(veiculo.laudo_link)
    nomes = list(ItemAvaliacao.objects.order_by("ordem", "nome").values_list("nome", flat=True))
    try:
        import anthropic
    except ImportError:
        raise LaudoError("A biblioteca anthropic não está instalada (pip install anthropic).")

    cliente = anthropic.Anthropic(api_key=chave)
    try:
        resposta = cliente.messages.create(
            model=getattr(settings, "ANTHROPIC_MODEL", "claude-sonnet-5-5"),
            max_tokens=1500,
            messages=[{"role": "user", "content": [
                {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                                "data": base64.b64encode(pdf).decode("ascii")}},
                {"type": "text", "text": PROMPT.replace("{itens}", "; ".join(nomes))},
            ]}],
        )
        texto = resposta.content[0].text
    except Exception as erro:  # rede, chave, limite de uso: mensagem clara sem derrubar a tela
        raise LaudoError(f"A IA não respondeu: {erro}")

    dados = normalizar(_extrair_json(texto), nomes)
    return ParecerLaudo.objects.create(
        veiculo=veiculo, url=veiculo.laudo_link, parecer=dados["parecer"], sugestoes=dados["itens"],
        pontos=dados["pontos"], nota_sugerida=dados["nota_sugerida"])
