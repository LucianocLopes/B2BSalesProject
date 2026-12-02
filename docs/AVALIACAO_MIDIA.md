# Avaliação técnica e fotos/vídeos do veículo

## Filtros do estoque
- **Marcas** e **Lojas** aceitam uma ou várias escolhas (caixas de seleção).
- O filtro por cor foi removido.

## Avaliação técnica
- Itens padrão (criados na primeira avaliação): teto, capô, para-choques, portas, laterais, colunas,
  paralamas, vidros, faróis, pintura, pneus, estepe, rodas, bancos, painel, ar condicionado, ferramentas,
  tapetes, motor, câmbio, suspensão, freios, direção, parte elétrica, peças internas e vazamentos.
- Para cada item: aspecto (bom, regular ou ruim), gasto previsto em reais e observações.
- Ao salvar, a nota de 0 a 10 é recalculada: metade vem do aspecto (ponderado, com peso dobrado para
  motor, freios, suspensão, direção, câmbio, parte elétrica e pneus) e metade dos gastos previstos
  em relação ao valor FIPE (ou à chamada, sem FIPE).
- Sem avaliação, a nota é 0. Com IA configurada (`ANTHROPIC_API_KEY`), a nota pode vir da IA; sem chave, usa as regras.
- Cada recálculo fica guardado (histórico de notas).

## Fotos e vídeos
- Fotos: JPG, PNG ou WebP. Vídeos: MP4, MOV ou WebM. Outros formatos são recusados.
- O tipo escolhido precisa combinar com a extensão do arquivo.
- No celular, o campo abre a câmera traseira.
- Remoção apaga o arquivo e o registro.

## Ficha do veículo
- Mostra a nota, a avaliação por item e as fotos/vídeos, além dos dados do cadastro.
- Avaliação e envio de mídia abrem no modal; ao concluir, a ficha é atualizada.

## Análise do laudo pela IA
- Na avaliação do veículo, o botão **Analisar laudo com IA** lê o PDF do link do laudo e devolve um parecer,
  sugestões de aspecto e observações por item, notas de atenção e uma nota sugerida.
- O PDF é enviado diretamente à IA, então laudos digitalizados também funcionam.
- **As sugestões não são aplicadas sozinhas.** O botão *Aplicar sugestões no formulário* só preenche os campos;
  a avaliação só é gravada ao clicar em *Salvar e recalcular nota*. A nota oficial continua sendo recalculada pelas regras.
- Alterações que ainda não foram salvas continuam na tela ao analisar.
- Segurança: o link precisa ser HTTPS, o download tem tempo limite de 20 s e tamanho máximo de 15 MB,
  e o conteúdo precisa ser um PDF.
- Sem `ANTHROPIC_API_KEY`, a análise mostra uma mensagem clara e nada é gravado.
- O parecer fica guardado no veículo (histórico) e o mais recente aparece na ficha.
