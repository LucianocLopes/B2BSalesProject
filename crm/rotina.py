"""Rotina diária de 60 minutos (aba 'Rotina Diária (1h)' da planilha de controle)."""

ROTINA = [
    {"bloco": "Bloco 1: Preparação e caça ao contato", "janela": "00 - 10", "minutos": 10,
     "foco": "Mapear lojistas da região e ligar no fixo para capturar nome e WhatsApp do comprador.",
     "meta": "5 a 8 lojas com WhatsApp", "criterio": "5 telefones de compradores capturados e inseridos na planilha."},
    {"bloco": "Bloco 2: 1ª onda WhatsApp", "janela": "10 - 20", "minutos": 10,
     "foco": "Disparo personalizado da lista de repasse para os contatos capturados.",
     "meta": "5 a 8 mensagens personalizadas", "criterio": "Mensagens enviadas com o nome do lojista e convite para ver o Status."},
    {"bloco": "Bloco 3: Follow-up e respostas", "janela": "20 - 35", "minutos": 15,
     "foco": "Responder dúvidas, enviar laudos e executar os contatos dos dias 3 e 5 da cadência.",
     "meta": "10 a 15 interações", "criterio": "Caixa de entrada zerada e leads em negociação respondidos."},
    {"bloco": "Bloco 4: 2ª onda ligações decisores", "janela": "35 - 45", "minutos": 10,
     "foco": "Ligar para os 3 a 5 lojistas mais quentes para alinhar proposta ou reserva.",
     "meta": "3 a 5 chamadas de 2 a 3 min", "criterio": "Pelo menos 1 proposta alinhada verbalmente."},
    {"bloco": "Bloco 5: Status do WhatsApp", "janela": "45 - 55", "minutos": 10,
     "foco": "Responder os leads quentes e postar no Status até 4 telas com os carros de melhor margem.",
     "meta": "Status publicado e leads respondidos", "criterio": "Todos os leads quentes do dia respondidos."},
    {"bloco": "Bloco 6: Organização", "janela": "55 - 60", "minutos": 5,
     "foco": "Registrar na planilha quem recontatar amanhã e quem disse 'não compro agora'.",
     "meta": "Funil atualizado para amanhã", "criterio": "Etapa e próxima ação de cada contato preenchidas."},
]


def total_minutos():
    return sum(b["minutos"] for b in ROTINA)
