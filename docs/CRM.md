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

## Cadastro completo do cliente (versão atual)
- **Dados da empresa:** CNPJ, razão social, nome fantasia, inscrição estadual, endereço completo (logradouro, número,
  complemento, bairro, cidade, UF, CEP), telefone e e-mail.
- **Sócios e representantes:** nome, papel (sócio, representante legal, procurador), CPF, RG e órgão expedidor,
  endereço, e-mail e telefone. Marcações de **administrador** e **decisor de compra**. Incluir, editar e remover
  pelo modal.
- **Documentos:** cartão CNPJ, contrato social, CNH de sócio ou representante, autorização para retirada,
  documento de pessoa autorizada e outros. Aceita PDF, JPG, PNG ou WEBP até 10 MB.
- **Propostas e resultado:** todas as propostas do cliente, com resultado: **êxito** (aceita com faturamento),
  **venda sem faturamento**, **sem êxito** (recusada ou cancelada) ou **em aberto**. Cada proposta tem faturamento
  realizado e situação da entrega (não iniciada, parcial, entregue, não se aplica). O resultado é registrado pelo
  modal "Registrar resultado" dentro da proposta.
- **Painel:** o faturamento do mês é a soma do faturamento registrado nas propostas aceitas.

## Pendente (próxima etapa)
- Prospecção ativa: roteiros de perguntas por perfil de cliente, com o que deve ser levantado em cada contato.
- Agendamentos de follow-up gerados automaticamente a partir da cadência de 7 dias.
- Análise por IA do cliente: pontos a melhorar e próximos passos para fechar o negócio.
- Tela única de CRM reunindo cadastro, relacionamento, propostas, prospecção e IA.

## Cadastro em abas (versão Gemini, sobreposta ao cadastro atual)
A ficha do cliente tem quatro abas, com a mesma lógica da proposta do Gemini:

| Aba | Conteúdo |
|---|---|
| Dados básicos | CNPJ, razão social, nome fantasia, inscrição estadual, endereço completo, telefone e e-mail |
| Decisores | Contatos que decidem a compra (`ContatoDecisor`), sem precisar ser sócios |
| Administradores | Sócios e administradores legais: CPF, RG, data de nascimento, estado civil, participação (%), grau de influência e marcações |
| Documentos | Cartão CNPJ, contrato social, alteração contratual, CNH de administrador, autorizações e outros, com vínculo opcional a um administrador |

### Regras
- **CNPJ:** validado pelos dígitos verificadores e único na base (não se repete entre clientes).
  Se houver CNPJs repetidos antes da migração, ela para e lista os números para correção.
- **CPF:** validado pelos dígitos verificadores.
- **Inscrição estadual:** aceita o número (com pontuação) ou `ISENTO`.
- **Participação:** a soma dos administradores não pode passar de 100%. Abaixo de 100%, a ficha mostra alerta.
- **Grau de influência:** Baixo, Médio, Alto ou Crítico / decisivo (padrão: Médio).
- **Documento:** pode haver vários do mesmo tipo (ex.: alterações contratuais ao longo do tempo).

### Migrações
- `crm/0007`: verifica CNPJ repetido, cria a unicidade, os campos de administrador, a tabela de decisores e o vínculo do documento.
- `crm/0008`: torna participação e grau de influência opcionais, com valores padrão.
