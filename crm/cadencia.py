"""Cadência de 7 dias (aba 'Cadência 7 Dias' da planilha de controle). Constante: não depende do banco."""

CADENCIA = [
    {"etapa": "Dia 1 (manhã)", "canal": "ligacao", "horario": "09:30 - 11:30",
     "objetivo": "Apresentação e captura do WhatsApp do decisor",
     "gatilho": "Novidade e conexão direta",
     "script": "Olá, [Nome], aqui é o [seu nome] da mesa de repasse. Temos entrado lotes com margem boa abaixo da "
               "FIPE. Qual seu WhatsApp direto para te mandar a lista da semana sem intermediários?",
     "objecao": "Se a recepção barrar: pedir o nome e o WhatsApp do comprador e desligar com cordialidade."},
    {"etapa": "Dia 1 (tarde)", "canal": "whatsapp", "horario": "14:00 - 15:30",
     "objetivo": "Envio do inventário e pedido para salvar o contato",
     "gatilho": "Praticidade e exclusividade",
     "script": "Fala, [Nome]! Segue a lista atualizada de repasses desta semana com valores e margem estimada. Salva "
               "meu contato aqui para acompanhar as oportunidades no Status antes do atacado geral.",
     "objecao": "Sem resposta em 4 horas: não insistir; seguir para o Dia 3."},
    {"etapa": "Dia 3", "canal": "audio", "horario": "10:30 - 12:00",
     "objetivo": "Oferta de veículo específico com alta margem",
     "gatilho": "Escassez e oportunidade única",
     "script": "Fala, [Nome], tudo bem? Acabou de entrar um lote periciado, abaixo da FIPE. Te mandei a foto abaixo. "
               "Se tiver interesse, me avisa antes que suba no grupo.",
     "objecao": "Se disser que não tem demanda: pedir o perfil de giro e anotar na planilha."},
    {"etapa": "Dia 5", "canal": "whatsapp", "horario": "15:00 - 16:30",
     "objetivo": "Quebra de objeção de procedência e margem",
     "gatilho": "Prova social e transparência",
     "script": "Boa tarde, [Nome]! Laudo cautelar aprovado e histórico limpo desse lote. Segue ficha técnica e laudo "
               "anexo. Dá uma olhada na margem bruta.",
     "objecao": "Se visualizar e não responder: enviar o Status do dia com os carros de melhor margem."},
    {"etapa": "Dia 7 (manhã)", "canal": "whatsapp", "horario": "11:00 - 12:00",
     "objetivo": "Encerramento do ciclo e permissão para reativar",
     "gatilho": "Respeito ao tempo do comprador",
     "script": "Fala, [Nome]! Como não tivemos retorno essa semana, imagino que o pátio esteja abastecido. Vou pausar "
               "os envios por aqui. Quando precisar repor com margem abaixo da FIPE, é só me chamar.",
     "objecao": "Mensagem final do ciclo: o próximo contato passa a ser por oportunidade, não por cadência."},
]


def proximo_passo(contatos_feitos):
    """Passo da cadência para quem já teve `contatos_feitos` contatos. Depois do Dia 7, volta à manutenção."""
    if contatos_feitos < len(CADENCIA):
        return CADENCIA[contatos_feitos]
    return None
