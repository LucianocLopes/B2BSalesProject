"""Leitura do laudo (PDF) do veículo e geração do parecer.

Ordem de obtenção do PDF:
1. arquivo enviado manualmente agora (quando o usuário envia pela tela);
2. arquivo já guardado no veículo (análises anteriores);
3. download do link cadastrado; se der certo, o arquivo é guardado no veículo.

Se o download falhar (por exemplo, 403 do site), o erro indica que o envio manual é necessário.
"""
import io
import urllib.error
import urllib.request

from django.core.files.base import ContentFile

from .laudo_analise import analisar_texto, formatar
from .laudo_criterios import avaliar_texto, texto_criterios
from .models import LaudoArquivo, ParecerLaudo

TAMANHO_MAXIMO = 15 * 1024 * 1024  # 15 MB
TIMEOUT = 20  # segundos
# Cabeçalhos de navegador: muitos sites recusam clientes que se apresentam como script (403).
CABECALHOS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept": "application/pdf,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}
MENSAGEM_403 = ("O site do laudo recusou o acesso automático (erro 403). "
                "Baixe o PDF no seu navegador e envie o arquivo nesta tela.")


class LaudoError(Exception):
    """Motivo claro para mostrar ao usuário. `precisa_upload` indica que o envio manual resolve."""

    def __init__(self, mensagem, precisa_upload=False):
        super().__init__(mensagem)
        self.precisa_upload = precisa_upload


def validar_pdf(conteudo):
    if not conteudo or not conteudo.startswith(b"%PDF"):
        raise LaudoError("O arquivo enviado não é um PDF.", precisa_upload=True)
    if len(conteudo) > TAMANHO_MAXIMO:
        raise LaudoError("O PDF do laudo é grande demais (limite de 15 MB).", precisa_upload=True)


def baixar_pdf(url):
    """Baixa o PDF do link. Qualquer falha marca `precisa_upload`, porque o envio manual resolve."""
    if not url or not url.lower().startswith("https://"):
        raise LaudoError("O link do laudo precisa começar com https://.", precisa_upload=True)
    requisicao = urllib.request.Request(url, headers=CABECALHOS)
    try:
        with urllib.request.urlopen(requisicao, timeout=TIMEOUT) as resposta:
            tipo = (resposta.headers.get("Content-Type") or "").lower()
            tamanho = resposta.headers.get("Content-Length")
            if tamanho and int(tamanho) > TAMANHO_MAXIMO:
                raise LaudoError("O PDF do laudo é grande demais (limite de 15 MB).", precisa_upload=True)
            dados = resposta.read(TAMANHO_MAXIMO + 1)
    except urllib.error.HTTPError as erro:
        if erro.code == 403:
            raise LaudoError(MENSAGEM_403, precisa_upload=True)
        raise LaudoError(f"Não foi possível baixar o laudo (erro {erro.code}). Envie o PDF nesta tela.",
                         precisa_upload=True)
    except (urllib.error.URLError, TimeoutError, ValueError) as erro:
        raise LaudoError(f"Não foi possível baixar o laudo: {erro}. Envie o PDF nesta tela.", precisa_upload=True)
    if not dados.startswith(b"%PDF") and "pdf" not in tipo:
        raise LaudoError("O link não entregou um PDF. Envie o PDF nesta tela.", precisa_upload=True)
    validar_pdf(dados)
    return dados


def guardar_pdf(veiculo, conteudo, origem, url=""):
    """Guarda o PDF no veículo (substitui o anterior, se houver)."""
    validar_pdf(conteudo)
    laudo, _ = LaudoArquivo.objects.get_or_create(veiculo=veiculo, defaults={"origem": origem})
    laudo.origem, laudo.url, laudo.tamanho = origem, url, len(conteudo)
    if laudo.arquivo:
        laudo.arquivo.delete(save=False)
    laudo.arquivo.save(f"laudo_{veiculo.placa}.pdf", ContentFile(conteudo), save=False)
    laudo.save()
    return laudo


def obter_pdf(veiculo):
    """PDF guardado no veículo; se não houver, baixa do link e guarda."""
    try:
        guardado = veiculo.laudo_arquivo
    except LaudoArquivo.DoesNotExist:
        guardado = None
    if guardado and guardado.arquivo:
        with guardado.arquivo.open("rb") as arq:
            return arq.read()
    conteudo = baixar_pdf(veiculo.laudo_link)
    guardar_pdf(veiculo, conteudo, origem="download", url=veiculo.laudo_link)
    return conteudo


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


def analisar_laudo(veiculo, pdf_enviado=None):
    """Obtém o PDF (enviado, guardado ou baixado), analisa e grava o parecer no veículo."""
    if pdf_enviado is not None:
        guardar_pdf(veiculo, pdf_enviado, origem="upload")
        pdf = pdf_enviado
    else:
        if not veiculo.laudo_link and not hasattr(veiculo, "laudo_arquivo"):
            raise LaudoError("Este veículo não tem link de laudo cadastrado. Envie o PDF nesta tela.",
                             precisa_upload=True)
        pdf = obter_pdf(veiculo)
    texto = extrair_texto(pdf)
    analise = analisar_texto(texto)
    if not analise["situacao"]:
        raise LaudoError("Não encontrei a situação geral no laudo. Confira se o PDF é um laudo de vistoria.",
                         precisa_upload=True)
    criterios = avaliar_texto(texto)
    url = veiculo.laudo_link or ""
    return ParecerLaudo.objects.create(
        veiculo=veiculo, url=url, parecer=f"{formatar(analise)} {texto_criterios(criterios)}",
        sugestoes=[], pontos=[], nota_sugerida=None)
