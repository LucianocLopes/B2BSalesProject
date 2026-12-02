# Contas, acessos e painel

## Contas (app accounts)
- **Cadastro:** o usuário informa nome, e-mail (que vira o login), telefone, cargo e senha. A conta fica
  inativa até confirmar o e-mail pelo link enviado.
- **Confirmação de e-mail:** o link tem um token com validade de tempo; uso único na prática, porque o token
  muda quando a conta é ativada.
- **Login e logoff:** entrar leva ao painel. Sair só por POST (botão no cabeçalho).
- **Esqueci minha senha:** envia o link de redefinição (válido por 24 horas). A resposta é a mesma existindo
  ou não a conta, para não revelar cadastros.
- **Minha conta:** nome, telefone e cargo, e a lista de apps liberados. Abre em modal ao clicar no nome do usuário, no canto superior direito.

## Acessos
- `PerfilUsuario.apps_liberados` define os apps que o usuário abre (`crm`, `stok`). Novos cadastros recebem
  `crm` e `stok`; administradores abrem todos.
- Telas do CRM exigem a liberação `crm` (decorador `acesso_app`), e sem ela respondem 403.
- O menu lateral só mostra o que está liberado.

## Painel (raiz do sistema)
Cabeçalho com a marca B2B Sales, o nome do usuário (link para Minha conta) e o botão Sair. Menu à esquerda, que recolhe para só os ícones ao clicar na marca. Indicadores:
- clientes na base;
- ligações previstas x realizadas no dia; visitas previstas x realizadas;
- agendamentos previstos x confirmados x realizados no dia;
- veículos no estoque, veículos entrantes (entraram hoje) e métrica válida;
- vendas realizadas x objetivo do mês e faturamento realizado x objetivo do mês.

Regras dos números:
- ligações e visitas vêm dos agendamentos do dia (`crm.Agendamento`, tipo e status);
- veículos entrantes são os que entraram no estoque hoje (`stok.Veiculo.criado_em`);
- vendas são as propostas com status "aceita" criadas no mês; faturamento é a soma do preço final dos itens;
- objetivos vêm de `MetaMensal`, cadastrada na área administrativa.

## Limitações conhecidas
- As telas do estoque e de propostas ainda não usam a verificação de acesso por app (o acesso à tela de
  estoque segue sem login, comentado nas views originais).
- Existem dois layouts: o painel e as contas usam o menu novo; as telas de estoque e CRM ainda usam o menu
  próprio do estoque. Unificar é o próximo passo.
- Venda não tem data de aceite; o mês usa a data de criação da proposta.

## Padrão de navegação
- A marca B2B Sales aparece em todas as telas (painel, estoque, CRM e propostas).
- Todas as telas têm o link "‹ Voltar ao painel" no cabeçalho e o item Painel no topo do menu.
- O recolhimento do menu é o mesmo em todas as telas e é lembrado no navegador.
