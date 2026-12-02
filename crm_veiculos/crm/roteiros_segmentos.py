"""Roteiros por tipo de negócio. Cada tipo tem 4 ciclos: 1 descoberta, 2 necessidades, 3 visita, 4 proposta."""
S, O, T = "sim_nao", "opcoes", "texto"
FORMA = (O, "Forma de aquisição preferida", "Capital próprio\nFinanciamento\nConsórcio\nLeasing\nTroca + diferença")
PRAZO = (O, "Prazo previsto para comprar", "Imediato (até 30 dias)\n1 a 3 meses\n3 a 6 meses\nSem previsão")
VISITA = (S, "Aceita receber uma visita para conhecer a operação?")
OBJ = (O, "Principal objeção", "Preço\nPrazo de entrega\nFinanciamento\nConfiança/procedência\nNenhuma")
VTAIL = [OBJ, (T, "Referências (concorrentes, indicações, de quem compra hoje)"), (S, "Aceita receber proposta formal?"),
         (O, "Próximo passo combinado", "Enviar proposta\nTest-drive/avaliação\nReunião com sócios\nAguardar retorno")]
C4 = [(S, "A proposta foi analisada?"), (O, "Situação", "Em análise\nNegociando valor\nAprovada\nRecusada"), OBJ,
      (S, "Depende de aprovação de sócios/diretoria?"), (T, "Condições que o cliente pediu para fechar")]


def _ciclos(tipo, label, c1, c2, c3):
    ab1 = f"Bom dia, aqui é [seu nome] da [empresa]. Falo com o responsável pelas compras da {label}? Posso tomar 3 minutos para entender como vocês trabalham?"
    ab2 = "Olá [nome], retomando nossa conversa sobre [ponto citado]. Mudou algo na operação desde então?"
    ab3 = "Agradeça o tempo e peça para conhecer a operação (pátio, frota, oficina) antes de falar de números. Observe e registre fotos."
    ab4 = "Olá [nome], liguei para saber o que achou da proposta e esclarecer qualquer ponto."
    enc = "Resuma o que entendeu, confirme WhatsApp/e-mail e combine data do próximo contato."
    mk = lambda c, nome, canal, obj, ab, perg: dict(tipo_negocio=tipo, ciclo=c, nome=f"{label} — {nome}", canal=canal,
                                                      objetivo=obj, abertura=ab, encerramento=enc, perguntas=perg)
    return [
        mk(1, "Descoberta", "ligacao", f"Entender a operação e quem decide na {label}.", ab1, c1),
        mk(2, "Necessidades e orçamento", "ligacao", "Qualificar tipo de veículo, valor, prazo e concorrência.", ab2, c2),
        mk(3, "Visita e levantamento", "visita", "Observar a estrutura e registrar referências para a proposta.", ab3, c3 + VTAIL),
        mk(4, "Proposta e fechamento", "ambos", "Acompanhar a proposta e fechar (ciclo repetido como manutenção).", ab4, C4),
    ]


ROTEIROS_SEGMENTOS = (
 _ciclos("loja_veiculos", "Loja de veículos",
  [(S, "Você é o responsável pela compra de veículos da loja?"),
   (O, "Perfil do estoque", "Populares\nSeminovos recentes\nPremium\nUtilitários/picapes\nMisto"),
   (O, "Tamanho do estoque", "Até 20\n21–50\n51–100\nAcima de 100"),
   (O, "Giro médio do estoque", "Até 30 dias\n31–60 dias\n61–90 dias\nMais de 90 dias"),
   (O, "Onde compra hoje", "Leilão\nParticulares\nTroca na loja\nOutros lojistas\nAtacado/repasse"),
   (S, "Trabalha com financiamento por parceiros?"),
   (S, "Sente falta de algum tipo de veículo no mercado?")],
  [(T, "Quais modelos e faixas de preço têm mais saída?"),
   (O, "Faixa de valor de compra", "Até R$ 40 mil\nR$ 40–80 mil\nR$ 80–150 mil\nAcima de R$ 150 mil"),
   (O, "Frequência de compra", "Semanal\nQuinzenal\nMensal\nEsporádica"),
   (S, "Compra em lote (3 ou mais veículos)?"), (S, "Já compra de outros atacadistas?"),
   (O, "Critério mais importante", "Preço\nProcedência/laudo\nVariedade\nCondição de pagamento\nPrazo de entrega"), VISITA],
  [(S, "O pátio é organizado e tem boa exposição?"), (O, "Nível do estoque observado", "Bom\nRegular\nPoucos veículos"),
   (T, "Veículos parados há muito tempo ou gargalos observados"), (T, "Concorrentes próximos"),
   (S, "Quer receber a lista de estoque periodicamente?")]),
 _ciclos("locadora", "Pequena locadora",
  [(S, "Você é o responsável pela frota e compras?"),
   (O, "Tamanho da frota", "Até 10\n11–30\n31–100\nAcima de 100"),
   (O, "Perfil dos contratos", "Diária\nMensal\nAssinatura\nMotoristas de aplicativo\nCorporativo"),
   (O, "Categoria predominante", "Econômicos\nSedãs\nSUV\nUtilitários/picapes\nVans"),
   (T, "Idade e quilometragem média da frota"),
   (O, "Ciclo de renovação", "12 meses\n24 meses\n36 meses\nPor quilometragem"),
   (S, "Pretende ampliar a frota nos próximos 12 meses?")],
  [(T, "Modelos mais demandados pelos clientes"),
   (O, "Faixa de investimento por unidade", "Até R$ 50 mil\nR$ 50–80 mil\nR$ 80–120 mil\nAcima de R$ 120 mil"), FORMA,
   (S, "Vende os veículos desativados da frota?"), (S, "Quer condições para compra de várias unidades?"), PRAZO, VISITA],
  [(O, "Estado geral da frota", "Bom\nRegular\nRuim"), (T, "Veículos parados ou com manutenção atrasada"),
   (S, "Possui controle de manutenção/rastreamento?"), (T, "Gargalos (ociosidade, inadimplência, sinistros)")]),
 _ciclos("transporte", "Empresa de transporte",
  [(S, "Você é o responsável pela frota e compras?"),
   (O, "Tipo de operação", "Carga fracionada\nCarga fechada\nPassageiros/fretamento\nEntregas urbanas\nOutro"),
   (O, "Composição da frota", "Utilitários/furgões\nVUC\nCaminhões leves\nCaminhões pesados\nVans"),
   (T, "Quantidade de veículos e idade média"),
   (O, "Quilometragem média mensal por veículo", "Até 3 mil km\n3–6 mil km\n6–10 mil km\nAcima de 10 mil km"),
   (S, "Algum contrato exige veículos de determinada idade?"),
   (S, "Pretende renovar ou ampliar a frota nos próximos 12 meses?")],
  [(O, "Veículo com maior necessidade", "Utilitário/furgão\nVUC\nCaminhão leve\nCaminhão pesado\nVan"),
   (O, "Maior dor hoje", "Custo de manutenção\nParadas por quebra\nConsumo de combustível\nIdade da frota\nFalta de veículos"),
   (S, "Possui veículos para dar na troca ou baixar?"), FORMA, PRAZO, VISITA],
  [(O, "Estado geral da frota", "Bom\nRegular\nRuim"), (S, "A garagem/pátio comporta a frota?"),
   (S, "Possui oficina própria?"), (T, "Principais clientes ou contratos")]),
 _ciclos("autopecas", "Autopeças",
  [(S, "Você é o responsável pelas compras de veículos/frota da loja?"),
   (O, "Tipo de loja", "Peças novas\nPeças usadas/desmanche\nPneus e acessórios\nMultimarcas"),
   (O, "Veículos usados nas entregas", "Motos\nUtilitários leves\nCarros\nVans/caminhões"),
   (T, "Quantidade de veículos de entrega e idade média"),
   (O, "Principais clientes", "Oficinas\nLojas\nConsumidor final\nFrotistas"),
   (S, "Pretende renovar ou ampliar a frota de entrega?"), FORMA],
  [(S, "Compra veículos para desmanche/aproveitamento de peças?"), (T, "Modelos mais procurados em peças"),
   (O, "Faixa de investimento por veículo", "Até R$ 30 mil\nR$ 30–60 mil\nR$ 60–100 mil\nAcima de R$ 100 mil"),
   (S, "Tem veículos para dar na troca?"), (S, "Tem interesse em indicar clientes (oficinas, lojas)?"), PRAZO, VISITA],
  [(O, "Estado da frota de entrega", "Bom\nRegular\nRuim"), (S, "Há espaço para veículos de desmanche?"),
   (T, "Veículos ou peças que a loja tem dificuldade de obter")]),
 _ciclos("oficina", "Mecânica / reparadora",
  [(S, "Você é o responsável pelas compras da oficina?"),
   (O, "Especialidade", "Mecânica geral\nFunilaria e pintura\nElétrica/injeção\nPesados\nMotos"),
   (O, "Porte", "Até 2 boxes\n3 a 5 boxes\nMais de 5 boxes"),
   (O, "Principais clientes", "Particulares\nFrotistas\nSeguradoras\nLocadoras"),
   (S, "Possui veículos de apoio (guincho, cortesia, entrega de peças)?"),
   (S, "Compra veículos para reparar e revender?"), (T, "Marcas que mais atende")],
  [(S, "Tem interesse em carro reserva/cortesia para clientes?"),
   (O, "Parceria de interesse", "Indicar clientes\nComprar veículos para reparo\nVender veículos reparados\nNenhuma"),
   (O, "Faixa de investimento por veículo", "Até R$ 30 mil\nR$ 30–60 mil\nR$ 60–100 mil\nAcima de R$ 100 mil"),
   (T, "Principais gargalos da oficina"), PRAZO, VISITA],
  [(T, "Estrutura observada (boxes, elevadores, pátio)"), (T, "Veículos aguardando no pátio"),
   (S, "O pátio comporta veículos para revenda?"), (O, "Organização geral", "Boa\nRegular\nPrecária")]),
)
ROTEIROS_SEGMENTOS = tuple(r for grupo in ROTEIROS_SEGMENTOS for r in grupo)
