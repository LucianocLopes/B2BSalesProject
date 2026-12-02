"""Leitura do laudo (PDF) do veículo e geração do parecer.

Fluxo: baixa o PDF do link do laudo (HTTPS, tempo e tamanho limitados), extrai o texto, analisa
(situação, observação do vistoriador, pontos para verificar e pneus) e grava o parecer no veículo.
A análise é local; não depende de IA.
"""
import io
import urllib.error
import urllib.request

from .laudo_analise import analisar_texto, formatar, pontos_para_verificar
from .models import ParecerLaudo

TAMANHO_MAXIMO = 15 * 1024 * 1024  # 15 MB
TIMEOUT = 20  # segundos


class LaudoError(Exception):
    """Motivo claro para mostrar ao usuário."""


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


def extrair_texto(pdf):
    """Texto de todas as páginas. PDF digitalizado (sem texto) não é lido e gera erro claro."""
    try:
        from pypdf import PdfReader
    except ImportError:
        raise LaudoError("A biblioteca pypdf não está instalada (pip install pypdf).")
    try:
        leitor = PdfReader(io.BytesIO(pdf))
        texto = "\n".join((pagina.extract_text() or "") for pagina in leitor.pages)
    except Exception as erro:
        raise LaudoError(f"Não foi possível ler o PDF: {erro}.")
    if not texto.strip():
        raise LaudoError("O PDF não tem texto legível (pode ser digitalizado). Peça ao vistoriador o laudo com texto.")
    return texto


def analisar_laudo(veiculo):
    """Baixa, lê e analisa o laudo. Grava o parecer no veículo e o devolve."""
    if not veiculo.laudo_link:
        raise LaudoError("Este veículo não tem link de laudo cadastrado.")
    texto = extrair_texto(baixar_pdf(veiculo.laudo_link))
    analise = analisar_texto(texto)
    if not analise["situacao"]:
        raise LaudoError("Não encontrei a situação geral no laudo. Confira se o PDF é um laudo de vistoria.")
    return ParecerLaudo.objects.create(
        veiculo=veiculo, url=veiculo.laudo_link, parecer=formatar(analise),
        sugestoes=[], pontos=[], nota_sugerida=None)
