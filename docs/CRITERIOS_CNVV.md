# Critérios do laudo pelo Manual de Vistoria Cautelar (CNVV)

Fonte: Manual de Vistoria Cautelar, CNVV. Aplicado ao texto do laudo em `stok/laudo_criterios.py`.

## Resultado
- Cada item tem um resultado: **aprovado**, **aprovado com restrição** ou **reprovado**.
- A situação do veículo é a pior entre os itens.
- Atenções não alteram o resultado: restrição tributária e falta de CRLV no CRLV/documentação, câmbio sem
  cadastro na BIN ou numeração obstruída, e pneus (o manual não trata pneus).

## Regras aplicadas (conforme decisões)
1. **Manual à risca.** Cada item segue o critério do manual.
2. **Reprovação** (somente o que o manual reprova):
   - Estrutura: oxidação/corrosão, trinca, deformação, perfuração, massa, solda, reparo estrutural significativo
     ou substituição que prejudique a estrutura original. Decisão: o laudo traz só "REPARADO", sem medida;
     trato reparo estrutural como reprovação e registro a justificativa para confirmar.
   - Identificação: divergência de numeração entre BIN, veículo e documento (chassi e motor).
   - Consulta: furto, roubo ou RENAJUD positivo; leilão positivo; parecer técnico de risco alto.
3. **Restrição** (aprovado com restrição): amassado ou dano leve em estrutura, numeração ilegível, incompleta,
   danificada ou ausente nas etiquetas VIS, gravação de vidro não original, indício de sinistro.
4. **CRLV:** restrição tributária, bloqueios e falta de CRLV ficam como **atenção**, não reprovam.
5. **Revistoria:** quando o resultado do manual difere da situação do laudo, o sistema sugere revistoria.
   - Laudo aprovado e manual reprova: revistoria.
   - Laudo com apontamento ou não conforme e manual não determina reprovação ou restrição: revistoria.
   - Demais diferenças de nível: revistoria.

## Fora do critério do manual
Mecânica, elétrica, pintura, estética (paralamas, capô, para-choque, laterais, interior), teste funcional,
histórico de proprietários, hodômetro e itens que o manual não lista (crashbox, câmbio, placas, pneus).

## Como o parecer aparece
O parecer traz, após a análise de situação e pontos, o resultado pelo manual: itens que reprovam, itens com
restrição, atenções e a sugestão de revistoria com o motivo.
