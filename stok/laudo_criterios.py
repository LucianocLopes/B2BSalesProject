"""Critérios do Manual de Vistoria Cautelar (CNVV) aplicados ao laudo.

Resultado por item: APROVADO, APROVADO COM RESTRIÇÃO ou REPROVADO. A situação do veículo é a pior entre os itens.
Atenções (CRLV, câmbio sem cadastro, pneus) são informadas, mas não alteram o resultado.
Estética, pintura, mecânica, elétrica, histórico de proprietários e hodômetro estão fora do manual.
Quando o resultado do manual difere da situação do laudo, o sistema sugere revistoria.
"""
import re

from .laudo_analise import analisar_texto, estado_pneu, resumo_pneus

APROVADO, RESTRICAO, REPROVADO = "APROVADO", "APROVADO COM RESTRIÇÃO", "REPROVADO"
NIVEL = {APROVADO: 0, RESTRICAO: 1, REPROVADO: 2}
NIVEL_LAUDO = {"APROVADO": 0, "APROVADO COM APONTAMENTO": 1, "NÃO CONFORME": 2}
PLACEHOLDERS = {"VEICULOSEMCRLV", "NAOPOSSUICADASTRO", "NUMERACAOOBSTRUIDA", "NADACONSTA"}

# Itens estruturais do manual (seção A). Ordem importa: o primeiro trecho encontrado vale.
ESTRUTURA = [
    ("PAINEL CORTA FOGO", "5. Painel corta-fogo"),
    ("PAINEL DIANT. INF", "1. Painel dianteiro"),
    ("TORRE DO AMORTECEDOR", "2. Torre do amortecedor"),
    ("LONGARINA", "3. Longarina"),
    ("PARALAMA INT", "4. Caixa de rodas dianteira"),
    ("CAIXA DE RODA", "15. Caixa de rodas"),
    ("ASSOALHO DO MONOBLOCO", "7. Assoalho central"),
    ("ASSOALHO DO PORTAMALAS", "10. Assoalho do porta-malas / caçamba"),
    ("CAIXA DE ESTEPE", "10. Assoalho do porta-malas / caçamba"),
    ("CAIXA DE AR", "8. Caixa de ar / soleira"),
    ("SOLEIRA", "8. Caixa de ar / soleira"),
    ("ESTRUTURA DO TETO", "11. Teto"),
    ("FOLHA DO TETO", "11. Teto"),
    ("FOLHA LAT. TRASEI", "13. Folha lateral"),
    ("PAINEL TRASEIRO", "14. Painel traseiro"),
]
# Itens que o laudo traz mas o manual não lista: informados como fora do critério.
FORA_DO_CRITERIO = ("CRASHBOX", "PAINEL TRAS. DA CABINE", "CONDIÇÕES DA CAÇAMBA", "ALONGAMENTO")


def _norm(texto):
    return re.sub(r"[^A-Z0-9]", "", (texto or "").upper())


def referencia_estrutural(item):
    u = item.upper()
    if "COLUNA" in u:
        for marca, ref in (("(A)", "6. Coluna dianteira"), ("(B)", "9. Coluna central"), ("(C)", "12. Coluna traseira")):
            if marca in u:
                return ref
        return None
    if any(f in u for f in FORA_DO_CRITERIO):
        return None
    for chave, ref in ESTRUTURA:
        if chave in u:
            return ref
    return None


def estado_estrutural(valor):
    """Critério do manual para um item estrutural. Retorna (resultado, motivo)."""
    v = valor.upper()
    if not v or "SEM AVARIAS" in v or "NÃO APLICADO" in v:
        return APROVADO, "sem avarias aparentes"
    if "CORROS" in v or "OXIDA" in v:
        return REPROVADO, "oxidação/corrosão"
    if any(t in v for t in ("TRINCA", "DEFORMA", "PERFUR", "SUBSTITU")) or re.search(r"\b(MASSA|SOLDA)\b", v):
        return REPROVADO, "trinca, deformação ou reparo estrutural"
    if "REPARA" in v:
        return REPROVADO, "reparo estrutural (confirmar a extensão do reparo)"
    if any(t in v for t in ("AMASSA", "AVARIA", "DANIFIC")):
        return RESTRICAO, "danificada ou levemente reparada"
    return RESTRICAO, "valor não reconhecido pelo critério; conferir"


def _valores_comparados(analise, secao, marcas):
    valores = []
    for i in analise["itens"]:
        if i["secao"] == secao and any(m in i["item"].upper() for m in marcas):
            valores.append((i["item"], i["valor"]))
    return valores


def _divergencia(analise, secao, marcas):
    """Numeração que não bate entre BIN, veículo e documento: reprova. Placeholders não contam."""
    valores = [(item, _norm(v)) for item, v in _valores_comparados(analise, secao, marcas)]
    validos = [v for _, v in valores if v and v not in PLACEHOLDERS]
    return len(validos) >= 2 and len(set(validos)) > 1, valores


def _ref_identificacao(secao, item):
    u = item.upper()
    if secao == "CHASSI":
        if any(m in u for m in ("NA BIN", "NO VEÍCULO", "NO DOCUMENTO")):
            return "1. Chassi (comparação BIN, veículo e documento)"
        return "1. Chassi"
    if secao == "MOTOR":
        if any(m in u for m in ("NA BIN", "NO VEÍCULO", "NO DOCUMENTO")):
            return "2. Motor (comparação BIN, veículo e documento)"
        return "2. Motor"
    if secao == "ETA'S":
        return "3. Etiquetas VIS (ETA)"
    if secao == "VIDROS":
        return "4. Gravação nos vidros"
    return None


def classificar_item_identificacao(secao, item, valor):
    v = valor.upper()
    if "DIVERG" in v or "NÃO COINCIDE" in v:
        return REPROVADO, "divergência de numeração"
    if any(t in v for t in ("ILEG", "INCOMPLET", "DANIFIC", "AUSENTE", "VIOLA", "ADULTER", "NÃO ORIGINAL", "REMARC")):
        return RESTRICAO, "numeração ilegível, incompleta, danificada, ausente ou não original"
    return APROVADO, "dentro do padrão"


def avaliar_texto(texto):
    analise = analisar_texto(texto)
    itens, fora = [], 0

    # Estrutura (seção A)
    for i in analise["itens"]:
        if i["secao"] != "ESTRUTURA VEICULAR":
            continue
        ref = referencia_estrutural(i["item"])
        if ref is None:
            if any(f in i["item"].upper() for f in FORA_DO_CRITERIO):
                fora += 1
            continue
        resultado, motivo = estado_estrutural(i["valor"])
        itens.append({"referencia": ref, "item": i["item"], "valor": i["valor"], "resultado": resultado, "motivo": motivo})

    # Identificação (seção B)
    for secao, marcas in (("CHASSI", ("NA BIN", "NO VEÍCULO", "NO DOCUMENTO")), ("MOTOR", ("NA BIN", "NO VEÍCULO", "NO DOCUMENTO"))):
        divergente, valores = _divergencia(analise, secao, marcas)
        if divergente:
            itens.append({"referencia": _ref_identificacao(secao, valores[0][0]), "item": f"{secao} (BIN x veículo x documento)",
                          "valor": "; ".join(f"{k}: {v}" for k, v in valores), "resultado": REPROVADO,
                          "motivo": "numeração divergente entre BIN, veículo e documento"})
    for i in analise["itens"]:
        if i["secao"] in ("CHASSI", "MOTOR"):
            if any(m in i["item"].upper() for m in ("NA BIN", "NO VEÍCULO", "NO DOCUMENTO")):
                continue  # comparação já feita
            resultado, motivo = classificar_item_identificacao(i["secao"], i["item"], i["valor"])
            itens.append({"referencia": _ref_identificacao(i["secao"], i["item"]), "item": i["item"], "valor": i["valor"],
                          "resultado": resultado, "motivo": motivo})
        elif i["secao"] in ("ETA'S", "VIDROS"):
            resultado, motivo = classificar_item_identificacao(i["secao"], i["item"], i["valor"])
            if i["secao"] == "VIDROS" and resultado == REPROVADO:
                resultado = RESTRICAO  # o manual não prevê reprovação para vidros
            if "NÃO OBRIGATÓRIO" in i["valor"].upper():
                continue
            itens.append({"referencia": _ref_identificacao(i["secao"], i["item"]), "item": i["item"], "valor": i["valor"],
                          "resultado": resultado, "motivo": motivo})

    # Consulta de restrições (seção C): furto/roubo/RENAJUD, leilão, sinistro e risco
    for linha in _linhas_secoes(texto, ("DOCUMENTAÇÃO", "HIST. VEICULAR")):
        u = linha.upper()
        if re.search(r"FURTO|ROUBO|RENAJUD", u) and "NENHUM REGISTRO" not in u:
            itens.append({"referencia": "C.1 e C.2 Furto, roubo e RENAJUD", "item": "Consulta", "valor": linha.strip(),
                          "resultado": REPROVADO, "motivo": "restrição de furto, roubo ou RENAJUD"})
        elif "LEILÃO" in u and "NENHUM REGISTRO" not in u and not re.search(r"NÃO\s+(\w+\s+)?LEIL", u):
            itens.append({"referencia": "C.4 Veículos ofertados em leilão", "item": "Consulta", "valor": linha.strip(),
                          "resultado": REPROVADO, "motivo": "passagem positiva em leilão"})
        elif "SINISTRO" in u and "NENHUM REGISTRO" not in u:
            itens.append({"referencia": "C.3 Indício de sinistro", "item": "Consulta", "valor": linha.strip(),
                          "resultado": RESTRICAO, "motivo": "indício de sinistro"})
        elif "RISCO ALTO" in u:
            itens.append({"referencia": "C.5 Parecer técnico", "item": "Consulta", "valor": linha.strip(),
                          "resultado": REPROVADO, "motivo": "parecer técnico de risco alto"})

    # Resultado: o pior item define a situação
    pior = max((NIVEL[i["resultado"]] for i in itens), default=0)
    situacao = {0: APROVADO, 1: RESTRICAO, 2: REPROVADO}[pior]

    # Atenções: não alteram o resultado
    atencoes = []
    for i in analise["itens"]:
        u, v = i["item"].upper(), i["valor"].upper()
        if i["item"] == "CRLV / pesquisa" or "RESTRIÇÃO TRIBUTÁRIA" in v:
            atencoes.append(f"restrição tributária/bloqueio no CRLV ({i['valor'].lower()})")
        if "SEM CRLV" in v or "VEICULO SEM CRLV" in v or "NÃO POSSUI CLRV" in v or "CRLV" in v and "SEM" in v:
            atencoes.append("veículo sem CRLV no ato da vistoria")
        if "CÂMBIO" in u and ("NÃO POSSUI CADASTRO" in v or "OBSTRU" in v):
            atencoes.append("câmbio sem cadastro na BIN ou numeração obstruída (fora do critério do manual)")
    if "NÃO POSSUI CLRV" in texto.upper() or "CARRO NÃO POSSUI CLRV" in texto.upper():
        atencoes.append("observação do vistoriador: veículo não possui CRLV")
    pneus = resumo_pneus(analise)
    if pneus:
        atencoes.append(pneus.rstrip(".") + " (fora do critério do manual)")
    atencoes = list(dict.fromkeys(atencoes))

    # Revistoria: o resultado do manual e a situação do laudo diferem
    nivel_laudo = NIVEL_LAUDO.get(analise["situacao"] or "", None)
    revistoria, motivo_revistoria = False, None
    if nivel_laudo is not None and nivel_laudo != pior:
        revistoria = True
        if nivel_laudo == 0:
            motivo_revistoria = (f"o laudo está aprovado, mas o manual indica {situacao.lower()} "
                                 f"({', '.join(sorted({i['motivo'] for i in itens if NIVEL[i['resultado']] == pior}))}).")
        elif pior == 0:
            motivo_revistoria = (f"o laudo aponta {analise['situacao'].lower()}, mas o manual não determina "
                                 "reprovação nem restrição nos itens do critério; sugerir revistoria para confirmar o apontamento.")
        else:
            motivo_revistoria = (f"o laudo indica {analise['situacao'].lower()} e o manual indica {situacao.lower()}; "
                                 "sugerir revistoria para confirmar o resultado.")

    return {
        "situacao_manual": situacao,
        "situacao_laudo": analise["situacao"],
        "itens": itens,
        "reprovacoes": [i for i in itens if i["resultado"] == REPROVADO],
        "restricoes": [i for i in itens if i["resultado"] == RESTRICAO],
        "atencoes": atencoes,
        "fora_do_criterio": fora,
        "revistoria": revistoria,
        "motivo_revistoria": motivo_revistoria,
    }


def _linhas_secoes(texto, secoes):
    """Linhas de texto dentro das seções pedidas (usado para as consultas de restrição)."""
    from .laudo_analise import SECOES
    atual, saida = "", []
    for linha in texto.splitlines():
        s = linha.strip().upper()
        achou = next((sec for sec in SECOES if s.startswith(sec)), None)
        if achou:
            atual = achou
            continue
        if atual in secoes and s:
            saida.append(linha)
    return saida


def texto_criterios(resultado):
    """Parágrafo do parecer com o resultado pelo manual, reprovações, restrições, atenções e revistoria."""
    partes = [f"Pelo Manual de Vistoria Cautelar (CNVV), a situação é {resultado['situacao_manual'].lower()}."]
    if resultado["reprovacoes"]:
        partes.append("Itens que reprovam: " + "; ".join(
            f"{i['referencia']} ({i['item'].lower()}: {i['motivo']})" for i in resultado["reprovacoes"]) + ".")
    if resultado["restricoes"]:
        partes.append("Itens com restrição: " + "; ".join(
            f"{i['referencia']} ({i['item'].lower()}: {i['motivo']})" for i in resultado["restricoes"]) + ".")
    if resultado["atencoes"]:
        partes.append("Atenção (não altera o resultado): " + "; ".join(resultado["atencoes"]) + ".")
    if resultado["revistoria"]:
        partes.append(f"Revistoria sugerida: {resultado['motivo_revistoria']}")
    else:
        partes.append("Revistoria não é necessária pelo critério atual.")
    return " ".join(partes)
