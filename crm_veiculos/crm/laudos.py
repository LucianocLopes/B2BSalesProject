"""Status do laudo a partir da cor da fonte da placa na planilha. Funções puras (sem banco)."""
import colorsys

# codigo, descrição, cor padrão (hex sem #), ordem
PADROES = [
    ("aprovado", "Aprovado", "00B050", 1),
    ("apontamento", "Apontamento", "FFA500", 2),
    ("nao_conforme", "Não conforme", "FF0000", 3),
    ("sem_laudo", "Sem laudo", "000000", 4),
]


def classificar_cor(rgb):
    """Recebe a cor da fonte no formato AARRGGBB ou RRGGBB (ou None/inválida) e devolve o código do laudo.
    Verde = aprovado; laranja = apontamento; vermelho = não conforme; preto, cinza, branco ou sem cor = sem laudo."""
    if not isinstance(rgb, str):
        return "sem_laudo"
    h = rgb.strip()[-6:]
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return "sem_laudo"
    hue, light, sat = colorsys.rgb_to_hls(r, g, b)
    if sat < 0.25 or light < 0.2:  # preto, cinza ou branco
        return "sem_laudo"
    graus = hue * 360
    if 70 <= graus <= 170:
        return "aprovado"
    if 15 <= graus < 45:
        return "apontamento"
    if graus < 15 or graus > 330:
        return "nao_conforme"
    return "sem_laudo"
