# Métrica, lotes e propostas

Documento de referência das regras desta versão (branch `fix/metrica-propostas-lotes`).

## Métrica do dia (staff)

- Uma métrica por dia. Na primeira abertura, copia as regras da vigente (ou o padrão: 1 veículo 0%, 2 veículos +1%, 3 ou mais +2%).
- Percentuais aceitam vírgula ou ponto (`3,5` ou `3.5`).
- Abas: **Regras gerais** (limite de pátio e descontos), **Escalonamento** (acréscimo por quantidade no lote), **Faixas de pátio** (acréscimo por período e se a faixa participa do escalonamento) e **Prévia** (desconto máximo produzido pelas regras salvas).
- Erros aparecem no topo do modal, com a aba onde estão.

## Desconto máximo de um veículo

1. Pátio até o limite (padrão 30 dias): desconto de pátio curto, sem escalonar (a menos que o escalonamento valha para todos).
2. Pátio acima do limite: desconto de pátio longo, com escalonamento pela quantidade do lote.
3. Faixas de pátio somam o acréscimo. Se a faixa estiver marcada como participante, ela também escalona; em conflito, a exclusão prevalece.
4. O tamanho do lote conta todos os veículos selecionados, elegíveis ou não.

## Lote

- Mostra o máximo de cada veículo, com a origem (base, faixa, escalonamento).
- O desconto digitado não pode passar do máximo nem ser negativo.
- O preço final é a chamada com desconto técnico menos o desconto aplicado, arredondado a centavos.

## Proposta

- Pode ser criada com cliente cadastrado, com um nome livre ou sem cliente.
- Guarda a métrica da ocasião e uma cópia dos valores de cada veículo. Mudanças no estoque não alteram propostas já criadas.
- A criação é tudo ou nada: um desconto inválido não grava nada.
- Status: rascunho, enviada, aceita, recusada, cancelada.

## Ficha do veículo

Mostra apenas dados do cadastro: identificação, valores (FIPE, chamada, desconto técnico e chamada com desconto técnico), origem (empresa e loja) e observações. Não mostra preços calculados nem limites.

## Pendências conhecidas

- Telas de estoque ainda sem `@login_required` (comentado nas views originais).
- Fotos e vídeos: rotas removidas até o módulo de mídia ser recriado.
- Exportação em PDF depende de `reportlab`, com Pillow compatível com a versão do Python.
