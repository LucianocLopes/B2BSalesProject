import csv, io, re, unicodedata
from decimal import Decimal, InvalidOperation
from django.conf import settings
from django.db.models import Max
from .models import Categoria, EmpresaEstoque, Loja, Marca, Metrica, Roteiro, StatusLaudo, Veiculo
from .precificacao import Regras, calcular_desconto, preco_unitario
from .laudos import PADROES, classificar_cor

# ---------- Importação de estoque ----------
ALIASES = {
    "empresa": ["empresa"],
    "placa": ["placa"],
    "categoria": ["categoria"],
    "marca": ["marca", "fabricante"],
    "modelo": ["modelo", "veiculo", "descricao"],
    "cor": ["cor"],
    "km": ["km", "quilometragem"],
    "tempo_patio": ["tp", "tempo de patio", "tempo patio", "tempo de patio tp", "dias de patio", "dias patio"],
    "loja": ["loja", "unidade"],
    "codigo_fipe": ["codigo fipe", "cod fipe", "fipe codigo"],
    "valor_fipe": ["valor fipe", "fipe", "preco fipe"],
    "valor_chamada": ["valor chamada", "valor de chamada", "valor da chamada", "chamada"],
    "desconto_tecnico": ["desconto tecnico", "desc tecnico", "desconto", "dt"],
}
LOOKUPS = {"empresa": EmpresaEstoque, "categoria": Categoria, "marca": Marca, "loja": Loja}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _dec(v):
    if v in (None, ""):
        return Decimal("0")
    if isinstance(v, (int, float, Decimal)):
        return Decimal(str(v))
    s = re.sub(r"[^\d,.\-]", "", str(v))
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s):  # "78.000" = milhar no padrão brasileiro
        s = s.replace(".", "")
    try:
        return Decimal(s or "0")
    except InvalidOperation:
        return Decimal("0")


def _ler(arquivo):
    """Devolve (valores, celulas). Só .xlsx traz celulas, que permitem ler a cor da fonte e o link da placa."""
    nome = arquivo.name.lower()
    if nome.endswith((".xlsx", ".xlsm")):
        import openpyxl
        dados = arquivo.read()
        wb_valores = openpyxl.load_workbook(io.BytesIO(dados), data_only=True)
        wb_celulas = openpyxl.load_workbook(io.BytesIO(dados))  # sem data_only: mantém fórmulas HYPERLINK
        valores = [list(r) for r in wb_valores.active.iter_rows(values_only=True)]
        celulas = [list(r) for r in wb_celulas.active.iter_rows()]
        return valores, celulas
    raw = arquivo.read()
    try:
        texto = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = raw.decode("latin-1")
    try:
        delim = csv.Sniffer().sniff(texto[:2048], delimiters=";,\t").delimiter
    except csv.Error:
        delim = ";"
    return list(csv.reader(io.StringIO(texto), delimiter=delim)), None


def _cor_celula(celula):
    cor = getattr(getattr(celula, "font", None), "color", None)
    rgb = getattr(cor, "rgb", None)
    return rgb if isinstance(rgb, str) else None


def _link_celula(celula):
    if celula.hyperlink is not None and celula.hyperlink.target:
        return celula.hyperlink.target
    valor = celula.value
    if isinstance(valor, str) and valor.upper().startswith("=HYPERLINK("):
        m = re.search(r'"(https?://[^"]+)"', valor)
        return m.group(1) if m else ""
    return ""


def status_laudo_por_codigo():
    """Garante os quatro status padrão (aprovado, apontamento, não conforme, sem laudo) e devolve um dicionário."""
    saida = {}
    for codigo, descricao, cor, ordem in PADROES:
        obj, _ = StatusLaudo.objects.get_or_create(codigo=codigo, defaults={"descricao": descricao, "cor_hex": cor, "ordem": ordem})
        saida[codigo] = obj
    return saida


def importar_estoque(arquivo, substituir=False):
    """Importa/atualiza veículos pela placa. Empresa, categoria, marca e loja são criadas nas tabelas próprias se
    ainda não existirem. Colunas ausentes no arquivo não alteram veículos já cadastrados."""
    rows, celulas = _ler(arquivo)
    if not rows:
        raise ValueError("Arquivo vazio.")
    cab = [_norm(c) for c in rows[0]]
    idx = {}
    for campo, nomes in ALIASES.items():
        for i, c in enumerate(cab):
            if c in nomes:
                idx[campo] = i
                break
    if not {"placa", "modelo", "valor_chamada"} <= set(idx):
        raise ValueError("Colunas obrigatórias não encontradas: placa, modelo e valor chamada.")
    get = lambda r, c: (r[idx[c]] if c in idx and idx[c] < len(r) else None)
    texto = lambda r, c: str(get(r, c) or "").strip()
    inteiro = lambda r, c: max(0, int(_dec(get(r, c))))
    cache = {}

    def obter(campo, nome):
        nome = str(nome or "").strip()
        if not nome:
            return None
        chave = (campo, nome.lower())
        if chave not in cache:
            cls = LOOKUPS[campo]
            cache[chave] = cls.objects.filter(nome__iexact=nome).first() or cls.objects.create(nome=nome)
        return cache[chave]

    criados = atualizados = ignorados = 0
    vistos = []
    status = status_laudo_por_codigo() if celulas is not None else {}
    for n, r in enumerate(rows[1:], start=1):
        placa, modelo = texto(r, "placa").upper(), texto(r, "modelo")
        if not placa or not modelo:
            ignorados += 1
            continue
        v = Veiculo.objects.filter(placa=placa).first() or Veiculo()
        novo = v.pk is None
        v.placa, v.modelo, v.ativo = placa, modelo, True
        for campo in LOOKUPS:
            if campo in idx:
                setattr(v, campo, obter(campo, get(r, campo)))
        if "cor" in idx:
            v.cor = texto(r, "cor")[:40]
        if "codigo_fipe" in idx:
            v.codigo_fipe = texto(r, "codigo_fipe")[:20]
        for campo in ("km", "tempo_patio"):
            if campo in idx:
                setattr(v, campo, inteiro(r, campo))
        for campo in ("valor_fipe", "valor_chamada", "desconto_tecnico"):
            if campo in idx:
                setattr(v, campo, _dec(get(r, campo)))
        if celulas is not None and "placa" in idx and idx["placa"] < len(celulas[n]):
            cel = celulas[n][idx["placa"]]
            v.laudo = status[classificar_cor(_cor_celula(cel))]
            v.laudo_link = _link_celula(cel)[:500]
        v.save()
        vistos.append(v.pk)
        criados += novo
        atualizados += not novo
    if substituir:
        Veiculo.objects.exclude(pk__in=vistos).update(ativo=False)
    return criados, atualizados, ignorados


# ---------- Roteiros ----------
def proximo_roteiro(empresa, canal="ligacao"):
    """Próximo ciclo ainda não feito; passando do último, repete o último (manutenção)."""
    base = Roteiro.objects.filter(ativo=True, canal__in=[canal, "ambos"])
    espec = base.filter(tipo_negocio=empresa.tipo_negocio) if empresa.tipo_negocio else base.none()
    qs = espec if espec.exists() else base.filter(tipo_negocio="todos")  # sem roteiro do tipo, usa o geral
    feitos = empresa.atendimentos.aggregate(m=Max("roteiro__ciclo"))["m"] or 0
    return qs.filter(ciclo__gt=feitos).first() or qs.last()


# ---------- Análise por IA ----------
def _contexto(empresa):
    hist = []
    for i in list(empresa.interacoes.all())[:10]:
        hist.append(f"- {i.data:%d/%m/%Y} [{i.get_tipo_display()}] {i.resumo} | Respostas: {i.resposta_cliente or '-'}")
    for v in empresa.visitas.all()[:3]:
        hist.append(f"- Visita {v.data:%d/%m/%Y}: espaço: {v.espaco_fisico or '-'}; frota: {v.veiculos_observados or '-'}; "
                    f"referências: {v.referencias or '-'}; necessidades: {v.necessidades or '-'}")
    for a in list(empresa.atendimentos.all())[:5]:
        qa = "; ".join(f"{r.pergunta_texto}: {r.valor}" for r in a.respostas.all() if r.valor)
        hist.append(f"- Roteiro ciclo {a.roteiro.ciclo} '{a.roteiro.nome}' ({a.data:%d/%m/%Y}, {a.canal}): {qa or '-'} | Obs: {a.observacoes or '-'}")
    vazias = [r.pergunta_texto for a in empresa.atendimentos.all() for r in a.respostas.all() if not r.valor]
    prox = proximo_roteiro(empresa)
    extra = ""
    if vazias:
        extra += "\nPerguntas dos roteiros ainda SEM resposta: " + "; ".join(dict.fromkeys(vazias))
    if prox:
        extra += f"\nPróximo roteiro previsto: ciclo {prox.ciclo} '{prox.nome}' ({prox.get_canal_display()}). Perguntas: " + "; ".join(p.texto for p in prox.perguntas.all())
    metrica = Metrica.vigente()
    regras = Regras.de(metrica)
    regras_txt = regras.resumo() if metrica else "nenhuma métrica definida (sem descontos)"
    estoque = []
    for v in Veiculo.objects.filter(ativo=True).select_related("marca", "categoria", "loja")[:40]:
        maximo = calcular_desconto(v.tempo_patio, 1, regras).total
        estoque.append(f"{v.marca or ''} {v.modelo} {v.cor} {v.km}km TP {v.tempo_patio}d - chamada c/ DT R$ "
                       f"{v.valor_chamada_com_desconto} - desc. máx. {maximo:.2f}% (1 un.), laudo: {v.laudo or 'sem laudo'} "
                       f"({v.categoria or '-'}, {v.loja or '-'})")
    decisores = "; ".join(f"{d.nome} ({d.cargo}, {d.papel_na_compra})" for d in empresa.decisores.all()) or "não cadastrados"
    return (f"Empresa: {empresa} | Tipo: {empresa.get_tipo_negocio_display() or '-'} | Segmento: {empresa.segmento or '-'} | {empresa.cidade}/{empresa.uf}\n"
            f"Decisores: {decisores}\nDias sem contato: {empresa.dias_sem_contato}\n"
            f"Histórico:\n" + ("\n".join(hist) or "- sem histórico") + extra + f"\n\nRegras de desconto vigentes: {regras_txt}\nEstoque atual (preço final para 1 unidade):\n" + ("\n".join(estoque) or "- vazio"))


def _regras(empresa):
    visitas = empresa.visitas.count()
    canal = "visita presencial" if (visitas == 0 or empresa.dias_sem_contato > 60) else "ligação telefônica"
    return (f"Sugestão automática (sem IA configurada):\n- Canal recomendado: {canal}.\n"
            f"- Próximo roteiro: {proximo_roteiro(empresa, 'visita' if canal.startswith('visita') else 'ligacao') or 'nenhum cadastrado'}.\n"
            f"- Retome os pontos da última interação e pergunte sobre renovação de frota, prazos e orçamento.\n"
            f"- Apresente os veículos do estoque compatíveis com o perfil '{empresa.segmento or 'do cliente'}'.\n"
            f"Configure ANTHROPIC_API_KEY para análises completas.")


def analisar_empresa(empresa):
    """Retorna (texto, fonte)."""
    if not settings.ANTHROPIC_API_KEY:
        return _regras(empresa), "regras"
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        msg = client.messages.create(
            model=settings.ANTHROPIC_MODEL, max_tokens=1200,
            system=("Você é um consultor de vendas B2B de veículos. O público são lojas de veículos, pequenas locadoras, transportadoras, "
                    "autopeças e oficinas: adapte os argumentos ao tipo (giro de estoque, custo por km/depreciação, parada por quebra, veículo de apoio). "
                    "Analise o histórico do cliente e responda em português, "
                    "de forma objetiva, com as seções: 1) Possíveis necessidades; 2) Canal sugerido (ligação ou visita) e por quê; "
                    "3) Roteiro curto para o contato; 4) Até 3 veículos do estoque com melhor aderência e argumento de venda, considerando a formação de lote (descontos escalonados por quantidade) e as regras de desconto vigentes; "
                    "5) Lacunas de informação e perguntas (abertas e fechadas) de aprofundamento para o próximo ciclo, sem repetir o que já foi respondido. "
                    "Não invente fatos que não estejam no histórico."),
            messages=[{"role": "user", "content": _contexto(empresa)}])
        return msg.content[0].text, "ia"
    except Exception as e:  # falha de rede/chave: não derruba o sistema
        return _regras(empresa) + f"\n\n(Erro ao chamar a IA: {e})", "regras"


# ---------- Avaliação técnica e negociação ----------
from .avaliacao import AvaliacaoPonto, calcular_nota  # noqa: E402


def referencia_avaliacao(veiculo):
    """Valor de referência para comparar gastos: valor FIPE, ou a chamada se não houver FIPE."""
    return veiculo.valor_fipe or veiculo.valor_chamada


def atualizar_nota(veiculo):
    """Recalcula e grava a nota técnica (IA quando configurada, senão regras)."""
    from .models import NotaTecnica
    avaliacoes = [AvaliacaoPonto(a.estado, a.gasto_previsto, _peso(a)) for a in veiculo.avaliacoes.select_related("item")]
    nota, gasto, texto = calcular_nota(avaliacoes, referencia_avaliacao(veiculo))
    fonte, justificativa = "regras", texto
    if settings.ANTHROPIC_API_KEY and avaliacoes:
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
            msg = client.messages.create(
                model=settings.ANTHROPIC_MODEL, max_tokens=500,
                system=("Você avalia veículos usados para revenda. Dê uma nota de 0 a 10 (10 = bom estado e pouco gasto "
                        "previsto). Responda somente em JSON: {\"nota\": número, \"justificativa\": \"texto curto\"}."),
                messages=[{"role": "user", "content": _resumo_avaliacao(veiculo)}])
            import json
            dados = json.loads(msg.content[0].text.strip().strip("`").removeprefix("json").strip())
            nota = Decimal(str(dados["nota"])).quantize(Decimal("0.1"))
            nota = min(max(nota, Decimal("0")), Decimal("10"))
            justificativa, fonte = str(dados.get("justificativa", texto))[:1000], "ia"
        except Exception as e:  # sem rede, chave inválida ou resposta fora do formato: usa regras
            justificativa = f"{texto} (IA indisponível: {e})"
    return NotaTecnica.objects.create(veiculo=veiculo, nota=nota, gasto_total=gasto, fonte=fonte,
                                      justificativa=justificativa)


def _peso(avaliacao):
    criticos = ("motor", "freio", "suspens", "direção", "câmbio", "parte elétrica", "pneus")
    return Decimal("2") if any(c in avaliacao.item.nome.lower() for c in criticos) else Decimal("1")


def _resumo_avaliacao(veiculo):
    linhas = [f"Veículo: {veiculo}, {veiculo.km} km, TP {veiculo.tempo_patio} dias, FIPE R$ {veiculo.valor_fipe}."]
    for a in veiculo.avaliacoes.select_related("item"):
        linhas.append(f"- {a.item} ({a.item.get_grupo_display()}): {a.get_estado_display()}, gasto previsto R$ {a.gasto_previsto}"
                      + (f". Obs: {a.observacao}" if a.observacao else ""))
    return "\n".join(linhas)


def limite_para_veiculo(veiculo, metrica=None):
    """Desconto máximo permitido para o modelo: o desconto máximo da métrica (TP e escalonamento do lote)."""
    from .precificacao import Regras, calcular_desconto
    from .avaliacao import LimiteNegociacao
    metrica = metrica or Metrica.vigente()
    return LimiteNegociacao(maximo=calcular_desconto(veiculo.tempo_patio, 1, Regras.de(metrica)).total)


def negociar_item(item, percentual, usuario, motivo=""):
    """Altera o desconto de um item da proposta, sem passar do limite do modelo. Registra o histórico."""
    from .avaliacao import preco_com_desconto
    from .models import HistoricoNegociacao
    metrica = item.proposta.metrica or Metrica.vigente()
    limite = limite_para_veiculo(item.veiculo, metrica)
    p = limite.validar(percentual)
    anterior = item.desconto_aplicado
    item.desconto_aplicado = p
    item.preco_final = preco_com_desconto(item.valor_tabela, p)
    item.save(update_fields=["desconto_aplicado", "preco_final"])
    HistoricoNegociacao.objects.create(item=item, de=anterior, para=p, limite_permitido=limite.maximo,
                                       motivo=motivo, usuario=usuario)
    return item


D0 = Decimal("0")


def _decimal_desconto(bruto):
    try:
        valor = Decimal(str(bruto or "0").replace(",", ".").strip() or "0")
    except InvalidOperation:
        raise ValueError(f"Desconto inválido: {bruto}")
    if not valor.is_finite():
        raise ValueError(f"Desconto inválido: {bruto}")
    return valor


def margem_detalhe(valor_minimo, fipe):
    """Devolve (diferença, percentual): diferença = FIPE − valor mínimo;
    percentual = diferença ÷ FIPE × 100. Retorna (None, None) quando não há FIPE."""
    fipe = Decimal(fipe or 0)
    if fipe <= 0:
        return None, None
    diferenca = (fipe - Decimal(valor_minimo)).quantize(Decimal("0.01"))
    percentual = (diferenca / fipe * 100).quantize(Decimal("0.01"))
    return diferenca, percentual


def simular_valores(pares, regras):
    """Recalcula preços e limites para um conjunto de veículos (o conjunto define o lote).
    `pares` = [(veiculo, desconto_pedido)]. Não grava nada: usado pelo botão Atualizar valores."""
    from .avaliacao import preco_com_desconto
    qtd = len(pares)
    saida = []
    for v, pedido_bruto in pares:
        aviso = ""
        try:
            pedido = _decimal_desconto(pedido_bruto)
        except ValueError:
            pedido, aviso = D0, "Valor inválido; usado 0%."
        limite = calcular_desconto(v.tempo_patio, qtd, regras).total
        if pedido > limite:
            aplicado, aviso = limite, f"Limitado ao máximo de {limite:.2f}% da métrica."
        elif pedido < 0:
            aplicado, aviso = D0, "Desconto negativo ajustado para 0%."
        else:
            aplicado = pedido
        preco = preco_com_desconto(v.valor_chamada_com_desconto, aplicado)
        if limite == 0 and not aviso:
            aviso = "Sem desconto permitido pela métrica vigente para este veículo."
        diferenca, pct = margem_detalhe(preco, getattr(v, "valor_fipe", 0))
        saida.append({"id": v.pk, "limite": f"{limite:.2f}", "aplicado": f"{aplicado:.2f}",
                      "minimo": f"{preco:.2f}",
                      "margem_valor": "—" if diferenca is None else f"{diferenca:.2f}",
                      "margem_pct": "—" if pct is None else f"{pct:.2f}", "aviso": aviso})
    return {"qtd": qtd, "itens": saida}


def criar_proposta(empresa, veiculos, usuario, decisor=None, descontos=None, **dados):
    """Gera a proposta com cópia dos valores, da métrica e da nota de cada veículo. Por padrão aplica o desconto
    máximo da métrica; `descontos` ({veiculo_pk: %}) define um percentual menor para algum item."""
    from .models import ItemProposta, Proposta
    from .precificacao import Regras, precificar_lote
    from .avaliacao import preco_com_desconto
    from django.db import transaction
    metrica = Metrica.vigente()
    itens = precificar_lote(veiculos, Regras.de(metrica))  # o lote da proposta define a quantidade
    descontos = descontos or {}
    with transaction.atomic():
        p = Proposta.objects.create(empresa=empresa, decisor=decisor, metrica=metrica, usuario=usuario, **dados)
        for it in itens:
            v = it.veiculo
            maximo = it.desconto.total
            aplicado = _decimal_desconto(descontos.get(v.pk, "0"))
            if aplicado < 0 or aplicado > maximo:
                raise ValueError(f"Desconto de {v.placa} fora do limite de {maximo}%.")
            nota = v.notas.first()
            ip = ItemProposta.objects.create(
                proposta=p, veiculo=v, placa=v.placa, descricao=str(v), tempo_patio=v.tempo_patio,
                valor_chamada=v.valor_chamada, desconto_tecnico=v.desconto_tecnico, valor_tabela=it.preco_tabela,
                desconto_maximo=maximo, desconto_aplicado=aplicado,
                preco_final=preco_com_desconto(it.preco_tabela, aplicado),
                nota_tecnica=nota.nota if nota else None)
            if aplicado > 0:
                from .models import HistoricoNegociacao
                HistoricoNegociacao.objects.create(item=ip, de=D0, para=aplicado, limite_permitido=maximo,
                                                   motivo="Desconto inicial", usuario=usuario)
    return p
