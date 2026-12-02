"""Análise do texto de um laudo de vistoria.

Entrega o que causou a situação (aprovado, com apontamento ou não conforme), a observação do vistoriador e os
pontos a verificar. Não classifica risco: a leitura é local e pode exigir revistoria, por erro de digitação
ou de interpretação do vistoriador.
"""
import re

SECOES = ["TESTE FUNCIONAL/ACESSÓRIOS", "OBSERVAÇÃO", "CHASSI", "MOTOR", "CÂMBIO", "ETA'S", "PLACAS", "VIDROS",
          "ESTRUTURA VEICULAR", "HIST. VEICULAR", "DOCUMENTAÇÃO", "CONST.(ESTÉTICA FRONTAL)", "CONST.(LAT. ESQ E DIR.)",
          "CONST.(INTERIOR E OUTROS)", "PNEUS VEÍCULOS LEVES", "MÓDULO DE VÍDEO", "OBSERVAÇÕES GERAIS", "FOTOS"]
SEM_OBSERVACAO = ("NADA CONSTA", "")
OK_VALOR = ["SEM AVARIAS", "BOAS CONDIÇÕES", "NÃO APLICADO", "NÃO POSSUI", "FUNCIONAL", "INTEIRO", "POSSUI",
            "DENTRO DOS PADRÕES", "REGIÃO ÍNTEGRA", "NENHUM REGISTRO", "COINCIDE COM O CHASSI", "PLAQUETA OK",
            "ETA DENTRO", "PLACA DENTROS", "NÃO OBRIGATÓRIO", "EM BOAS CONDIÇÕES", "GRAVAÇÃO ORIGINAL"]
ATENCAO = ["AVARIA", "PEQUENA AVARIA", "PEQUENO REPARO", "DESGASTADO", "DANIFICADO", "NÃO FUNCIONAL", "AVARIADO",
           "AUSENTE", "OBSTRUÍDA", "NÃO POSSUI CADASTRO", "NÃO ORIGINAL", "CORROSÃO", "AMASSADO", "REPARADO",
           "DEFORMADO", "TRINCADO", "TWI MENOR"]
ESTRUTURAIS_SECOES = ("ESTRUTURA VEICULAR", "CHASSI", "MOTOR", "CÂMBIO")
SITUACAO_FRASE = {
    "APROVADO": "Aprovado",
    "APROVADO COM APONTAMENTO": "Aprovado com apontamentos",
    "NÃO CONFORME": "não conforme",
}


def _secao(linha, atual):
    s = linha.strip().upper()
    for sec in SECOES:
        if s.startswith(sec):
            return sec
    return atual


def _severidade(secao, item, valor):
    v = valor.upper()
    if v in ("NÃO", "SIM", "NADA CONSTA") or "NENHUM REGISTRO" in v:
        return "ok"
    if "RESTRIÇÃO" in v or "BLOQUEIO" in v:
        return "critico"
    problema = any(a in v for a in ATENCAO if a != "AVARIA") or "AVARIA ATÉ" in v or "PEQUENA AVARIA" in v
    if any(o in v for o in OK_VALOR) and not problema and "NÃO FUNCIONAL" not in v:
        return "ok"
    if secao in ESTRUTURAIS_SECOES and any(c in v for c in ("AMASSADO", "CORROSÃO", "REPARADO", "DEFORMADO", "TRINCADO")):
        return "critico"
    if any(a in v for a in ATENCAO):
        return "atencao"
    return "ok"


def analisar_texto(texto):
    """Lê o texto extraído do laudo e devolve situação, observações e itens classificados."""
    linhas = texto.splitlines()
    situacao = None
    for i, l in enumerate(linhas):
        if "SITUAÇÃO GERAL" in l.upper():
            situacao = next((x.strip().upper() for x in linhas[i + 1:i + 5] if x.strip()), None)
            break
    observacoes, secao, itens = [], "", []
    for l in linhas:
        nova = _secao(l, secao)
        if nova != secao:
            secao = nova
            continue
        if secao == "OBSERVAÇÃO" and l.strip() and not l.strip().upper().startswith("OBSERVA"):
            observacoes.append(" ".join(l.split()))
        m = re.match(r"^\s{0,14}•?\s*([A-ZÇÃÕÉÍÁÚÊÔ0-9][^:\n]{2,90}?)\s*:\s+(.+?)\s*$", l)
        if m and secao and secao not in ("OBSERVAÇÃO", "MÓDULO DE VÍDEO", "FOTOS", "OBSERVAÇÕES GERAIS"):
            item, valor = " ".join(m.group(1).split()), m.group(2).strip()
            itens.append({"secao": secao, "item": item, "valor": valor, "sev": _severidade(secao, item, valor)})
        if secao == "DOCUMENTAÇÃO" and re.search(r"RESTRIÇÃO|BLOQUEIO", l, re.I):
            itens.append({"secao": secao, "item": "CRLV / pesquisa", "valor": " ".join(l.split()), "sev": "critico"})
    obs = " ".join(observacoes).strip()
    return {"situacao": situacao, "observacao": "" if obs.upper() in SEM_OBSERVACAO else obs, "itens": itens}


ESTETICO_LEVE = ("AVARIA ATÉ 10CM", "PEQUENA AVARIA", "PEQUENAS AVARIAS")
PNEU_SECAO = "PNEUS VEÍCULOS LEVES"


def estado_pneu(valor):
    """bom: em boas condições (TWI ≥ 1,6 mm); ruim: TWI < 1,6 mm, desgastado/danificado ou ausente/avariado;
    regular: desgaste sem indicação de TWI abaixo de 1,6 mm."""
    v = valor.upper()
    if "AUSENTE" in v:
        return "ausente"
    if "TWI MENOR" in v or "DANIFICADO" in v or "AVARIADO" in v:
        return "ruim"
    if "BOAS CONDIÇÕES" in v:
        return "bom"
    if "DESGASTADO" in v:
        return "regular"
    return None


def resumo_pneus(analise):
    """Frase de pneus: dianteiros, traseiros e estepe, como está no laudo."""
    pneus = {}
    for i in analise["itens"]:
        if i["secao"] != PNEU_SECAO or not i["item"].upper().startswith("PNEU"):
            continue
        estado = estado_pneu(i["valor"])
        if estado:
            pneus[i["item"].upper()] = estado
    if not pneus:
        return ""

    def eixo(chave_eixo):
        return {k: v for k, v in pneus.items() if chave_eixo in k}

    def texto(nome, dados, singular=False):
        valores = set(dados.values())
        if not valores:
            return None
        if singular:
            estado = next(iter(valores))
            return {"bom": f"estepe bom", "regular": "estepe regular",
                    "ruim": "estepe precisa trocar", "ausente": "estepe ausente"}[estado]
        if valores == {"bom"}:
            return f"{nome} bons"
        if valores == {"regular"}:
            return f"{nome} regulares"
        if valores <= {"ruim", "ausente"}:
            return f"{nome} precisam trocar"
        partes = []
        for k, v in dados.items():
            lado = "direito" if "DIREITO" in k else "esquerdo"
            partes.append(f"{lado} {v.replace('ausente', 'ausente').replace('ruim', 'precisa trocar')}")
        return f"{nome}: " + ", ".join(partes)

    dianteiros = texto("dianteiros", eixo("DIANTEIRO"))
    traseiros = texto("traseiros", eixo("TRASEIRO"))
    estepe = texto("", eixo("ESTEPE"), singular=True)
    partes = [p for p in (dianteiros, traseiros) if p]
    frase = "Pneus " + " e ".join(partes) if partes else "Pneus"
    if estepe:
        frase += f"; {estepe}"
    return frase + "."


def pontos_para_verificar(analise):
    """Achados a verificar: críticos e de atenção não estéticos. Avarias estéticas leves viram um resumo."""
    vistos, pontos, estetico = set(), [], 0
    for sev in ("critico", "atencao"):
        for i in analise["itens"]:
            if i["sev"] != sev:
                continue
            chave = (i["item"], i["valor"])
            if chave in vistos:
                continue
            vistos.add(chave)
            if i["secao"] == PNEU_SECAO:
                continue
            if sev == "atencao" and any(e in i["valor"].upper() for e in ESTETICO_LEVE):
                estetico += 1
                continue
            pontos.append(f"{i['item'].lower()} ({i['valor'].lower()})")
    if estetico:
        pontos.append(f"{estetico} avaria(s) estética(s) leve(s) até 10 cm")
    return pontos


def _lista(itens):
    if len(itens) <= 1:
        return "".join(itens)
    return ", ".join(itens[:-1]) + " e " + itens[-1]


def formatar(analise):
    """Texto no formato combinado: situação, observação e pontos para verificar."""
    sit = SITUACAO_FRASE.get(analise["situacao"] or "", (analise["situacao"] or "indefinida").capitalize())
    obs = analise["observacao"]
    if analise["situacao"] == "APROVADO":
        inicio = (f"Laudo analisado está {sit} mas possui observações de {obs.lower()}." if obs
                  else f"Laudo analisado está {sit}, sem observações descritas.")
    elif analise["situacao"] == "APROVADO COM APONTAMENTO":
        inicio = (f"Laudo analisado está {sit} e consta as seguintes observações {obs.lower()}." if obs
                  else f"Laudo analisado está {sit}, sem observações descritas.")
    else:
        inicio = (f"Laudo analisado {sit} e consta a seguinte observação {obs.lower()}." if obs
                  else f"Laudo analisado {sit}, sem observações descritas.")
    pontos = pontos_para_verificar(analise)
    pneus = resumo_pneus(analise)
    if pontos:
        texto = f"{inicio} Possui alguns pontos para verificar como {_lista(pontos)}."
    else:
        texto = f"{inicio} Não há pontos adicionais para verificar."
    return f"{texto} {pneus}".strip()
