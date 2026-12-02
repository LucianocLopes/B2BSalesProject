"""Integração com a IA (Anthropic). Único ponto de chamada, usado por estoque (nota técnica) e crm (análises).

Sem ANTHROPIC_API_KEY, as funções devolvem None e cada módulo usa suas regras locais.
"""
from django.conf import settings


def disponivel():
    return bool(getattr(settings, "ANTHROPIC_API_KEY", ""))


def gerar_texto(sistema, conteudo, max_tokens=1000):
    """Chama o modelo e devolve o texto, ou None se a IA não estiver configurada ou falhar."""
    if not disponivel():
        return None
    try:
        import anthropic
        cliente = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        resposta = cliente.messages.create(
            model=settings.ANTHROPIC_MODEL, max_tokens=max_tokens, system=sistema,
            messages=[{"role": "user", "content": conteudo}])
        return resposta.content[0].text
    except Exception:  # rede, chave ou formato: o chamador usa a regra local
        return None
