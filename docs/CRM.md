# CRM de prospecção (app crm)

Baseado na planilha "Controle de Prospecção B2B — Repasse de Veículos".

## O que tem
- **Cliente:** loja ou empresa compradora do CRM (antes era `Cliente` no app core). A `Empresa` do app stok é o proprietário do veículo e não se confunde com o cliente. Guarda região, comprador
  decisor, WhatsApp direto, telefone comercial, perfil de compra, margem média desejada, frequência de compra,
  faixa de preço e ano, etapa do funil, status no WhatsApp, próxima ação e histórico de objeções.
- **Interação:** cada contato registrado (do cliente) (ligação, WhatsApp, áudio, Status, visita, e-mail), com resumo e
  resultado. Registrar um contato atualiza a data do último contato e, se informado, a próxima ação.
- **Etapas:** prospectado, lista enviada, follow-up dia 1-7, lead quente, comprador ativo, sem interesse.
- **Cadência de 7 dias:** cinco passos (Dia 1 manhã e tarde, Dia 3, Dia 5, Dia 7), com horário, objetivo,
  script e tratamento de objeção. A ficha da empresa mostra o próximo passo conforme os contatos já feitos.
- **Rotina de 1 hora:** seis blocos (60 minutos), com meta e critério de conclusão.

## Regras
- Clientes são cadastrados por qualquer usuário logado; o responsável é quem cadastrou.
- A migração `crm/0002` copia os `Cliente` do core para o CRM mantendo o id; `stok/0006` liga as propostas
  ao cliente; `crm/0003` renomeia o modelo do CRM de `Empresa` para `Cliente`; `core/0002` remove o modelo antigo.

## Próximos passos
- Biblioteca de scripts editável (hoje os scripts são fixos, da planilha).
- Lembretes de próxima ação e fila do dia.
- Painel de propostas em aberto por cliente.
- Modelos de mensagem (lista de lote, oferta sniper, reativação) para copiar com um clique.
