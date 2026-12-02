from django.core.management.base import BaseCommand
from crm.models import Pergunta, Roteiro
from crm.roteiros_segmentos import ROTEIROS_SEGMENTOS

S, O, T = "sim_nao", "opcoes", "texto"
ROTEIROS = [
 dict(ciclo=1, nome="Descoberta", canal="ligacao",
  objetivo="Identificar quem decide e entender a frota atual e a intenção de compra.",
  abertura="Bom dia, aqui é [seu nome] da [empresa]. Falo com [nome]? Posso tomar 3 minutinhos para entender como vocês trabalham com veículos?",
  encerramento="Agradeça, confirme WhatsApp/e-mail, resuma o que entendeu e combine a data do próximo contato.",
  perguntas=[
   (S, "Você é quem decide a compra de veículos?", "", "Se não, pergunte quem decide e cadastre."),
   (T, "Quem mais participa da decisão (cargo)?", "", ""),
   (O, "Como é composta a frota hoje?", "Leves (passeio)\nUtilitários\nPicapes\nVans/furgões\nCaminhões\nMista\nNão possui frota", ""),
   (T, "Quantos veículos possuem e qual a idade média?", "", "Pergunta aberta: deixe o cliente falar."),
   (S, "Pretendem renovar ou ampliar a frota nos próximos 12 meses?", "", ""),
   (O, "Forma de aquisição preferida", "À vista\nFinanciamento\nConsórcio\nLeasing\nLocação", ""),
   (O, "De quem costumam comprar hoje?", "Concessionárias\nMultimarcas\nLeilão\nLocadoras\nOutro", ""),
  ]),
 dict(ciclo=2, nome="Necessidades e orçamento", canal="ligacao",
  objetivo="Qualificar: tipo de veículo, faixa de valor, prazo e concorrência.",
  abertura="Olá [nome], aqui é [seu nome]. Na última conversa você comentou sobre [retome um ponto]. Mudou algo desde então?",
  encerramento="Confirme o que foi levantado e ofereça uma visita para conhecer a operação.",
  perguntas=[
   (S, "Houve mudança na frota ou na operação desde o último contato?", "", ""),
   (O, "Tipo de veículo com maior necessidade", "Hatch\nSedan\nSUV\nPicape\nVan/furgão\nCaminhão leve\nCaminhão pesado\nOutro", ""),
   (O, "Faixa de investimento por unidade", "Até R$ 50 mil\nR$ 50–100 mil\nR$ 100–200 mil\nAcima de R$ 200 mil", ""),
   (O, "Prazo previsto para comprar", "Imediato (até 30 dias)\n1 a 3 meses\n3 a 6 meses\nSem previsão", ""),
   (S, "Possui veículos para dar na troca?", "", ""),
   (S, "Já pediu proposta a algum concorrente?", "", "Se sim, anote qual na observação."),
   (T, "O que mais pesa na decisão (preço, prazo, garantia, manutenção...)?", "", ""),
   (S, "Aceita receber uma visita para conhecer a operação?", "", ""),
  ]),
 dict(ciclo=3, nome="Visita e levantamento", canal="visita",
  objetivo="Observar a operação, registrar espaço, frota e referências para montar a proposta.",
  abertura="Apresente-se, agradeça o tempo e peça para conhecer o pátio/operação antes de conversar sobre números.",
  encerramento="Resuma as necessidades, combine o envio da proposta e registre fotos e espaço na visita.",
  perguntas=[
   (O, "Estado geral da frota observada", "Bom\nRegular\nRuim", ""),
   (S, "Há veículos antigos ou com manutenção atrasada?", "", ""),
   (S, "A estrutura (pátio/vagas) comporta a frota atual?", "", ""),
   (T, "Veículos do nosso estoque que o cliente demonstrou interesse", "", ""),
   (O, "Principal objeção", "Preço\nPrazo de entrega\nFinanciamento\nConfiança/marca\nNenhuma", ""),
   (T, "Referências (concorrentes, indicações, de quem compra hoje)", "", ""),
   (S, "Aceita receber proposta formal?", "", ""),
   (O, "Próximo passo combinado", "Enviar proposta\nTest-drive\nReunião com diretoria\nAguardar retorno", ""),
  ]),
 dict(ciclo=4, nome="Proposta e fechamento", canal="ambos",
  objetivo="Acompanhar a proposta, tratar objeções e fechar. Este ciclo se repete como manutenção.",
  abertura="Olá [nome], estou ligando para saber o que achou da proposta e se posso esclarecer algum ponto.",
  encerramento="Confirme o próximo passo e a data. Se fechado, combine documentação e entrega.",
  perguntas=[
   (S, "A proposta foi analisada?", "", ""),
   (O, "Situação", "Em análise\nNegociando valor\nAprovada\nRecusada", ""),
   (O, "Principal objeção", "Preço\nPrazo de entrega\nFinanciamento\nConfiança/marca\nNenhuma", ""),
   (S, "Depende de aprovação da diretoria?", "", ""),
   (T, "Condições que o cliente pediu para fechar", "", ""),
  ]),
]


class Command(BaseCommand):
    help = "Cria roteiros padrão para negócios de veículos (não duplica)."

    def handle(self, *a, **k):
        for r in ROTEIROS + list(ROTEIROS_SEGMENTOS):
            r = dict(r)
            perguntas = r.pop("perguntas")
            rot, novo = Roteiro.objects.get_or_create(nome=r["nome"], defaults=r)
            if novo:
                for n, q in enumerate(perguntas, 1):
                    tipo, texto, ops, dica = (tuple(q) + ("", ""))[:4]
                    Pergunta.objects.create(roteiro=rot, ordem=n, tipo=tipo, texto=texto, opcoes=ops, dica=dica)
            self.stdout.write(f"{'criado' if novo else 'já existe'}: {rot}")
