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

## Análise do laudo (PDF)
- O botão **Analisar laudo** na avaliação lê o PDF do link do laudo e gera o parecer, sem IA.
- O parecer traz: a situação geral (aprovado, aprovado com apontamentos ou não conforme), a observação do
  vistoriador (ou "sem observações descritas"), os pontos para verificar e a situação dos pneus.
- Pontos para verificar: itens críticos (ex.: estrutura amassada, corrosão, reparos, restrição no CRLV) e de
  atenção não estéticos. Avarias estéticas leves (até 10 cm) aparecem como contagem.
- Pneus: bom (em boas condições, TWI ≥ 1,6 mm), regular (desgaste sem TWI abaixo de 1,6 mm), ruim
  (TWI < 1,6 mm, desgastado ou danificado) ou ausente. O estepe entra na mesma frase.
- Não há classificação de risco: a análise diz o que causou a situação e os pontos relacionados. Erros de
  digitação ou interpretação pedem revistoria.
- Não altera a avaliação. Requer o PDF com texto (laudo digitalizado não é lido).
- **Obtenção do PDF, nesta ordem:**
  1. arquivo enviado manualmente agora pela tela;
  2. arquivo já guardado no veículo (análises anteriores, sem novo download);
  3. download do link cadastrado, com cabeçalhos de navegador. Se der certo, o PDF é guardado no veículo.
- **Falha do download** (403, erro do site, página que não é PDF, link sem https): a tela mostra o motivo e
  libera o campo **Enviar PDF e analisar**. O arquivo enviado é validado (precisa ser PDF e ter até 15 MB),
  guardado no veículo e analisado. Um novo envio substitui o arquivo anterior.
- O veículo mostra de onde veio o laudo guardado (baixado do link ou enviado manualmente) e quando.
- Arquivos ficam em `media/laudos/AAAA/MM/`.
- Biblioteca: pypdf.
