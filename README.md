# Brasil · Comissão de Valores Mobiliários

Mercado de capitais brasileiro, companhias abertas, fundos, ofertas públicas, intermediários, auditoria e divulgação de informações. Inclui resoluções, instruções históricas, deliberações, decisões conjuntas, portarias, pareceres de orientação, ofícios circulares e notas explicativas. Para pareceres e ofícios, registre a natureza interpretativa. A série histórica de processos sancionadores e decisões individuais do Colegiado fica fora da contagem inicial.

## Onde pesquisar

O [acervo em Markdown deste repositório](acervo/) organiza um arquivo por ato, espécie e ano. O [relatório de cobertura da edição inicial](https://github.com/BrunooMoniz/normas-cvm/tree/0d3002402351d3abef6f8c3c6ac3ad16fbc41e16/COBERTURA.md) descreve as séries. A edição de partida informa **2.611 registros**. A contagem é do compilador.

Consulte os textos em `acervo/`. A carga em lote usa a revisão em `fontes.json`. Para pesquisar no computador, execute `git grep -in pagamento -- acervo/ complementos/` após clonar este repositório. A edição inicial está identificada em [fontes.json](fontes.json).

## Vigência e atualização

Confira o texto original ou consolidado, os anexos, o dispositivo alterador ou revogador e sua data de efeitos na [consulta oficial](https://conteudo.cvm.gov.br/legislacao/). O marcador de revogação e o texto convertido do acervo auxiliar exigem conferência para a data do fato pesquisado. O histórico Git permite recuperar a edição consultada.

A atualização diária no Codex consulta a fonte oficial e o DOU, confere alterações na compilação de [Bruno Moniz](https://github.com/BrunooMoniz/normas-cvm) e registra atos novos, correções e lacunas. Para pesquisa histórica, guarde o identificador do commit junto da referência oficial.

## Conferência com o órgão emissor

Consulte as [vigências documentadas por dispositivo](auditoria/vigencia-documentada.md), os [PDFs oficiais das portarias históricas](auditoria/consolidacao/) e o [relatório de redações](auditoria/resultado.json). A publicação no DOU, o início da vigência e os efeitos de cada dispositivo podem ter datas distintas.

Os [atos institucionais complementares](auditoria/portarias-institucionais/LEIA-ME.md) incluem 23 portarias de gestão ausentes da compilação inicial, com texto pesquisável e PDF oficial. Para a evolução histórica, a [tabela da CVM](auditoria/consolidacao/datas-de-entrada-em-vigor.json) identifica datas de entrada em vigor das resoluções examinadas no projeto de revisão e consolidação.

## Conferência de 2 de dezembro de 2026

O confronto cobriu as 2.611 fichas em nove séries do catálogo da CVM. A coluna de revogação registrou 1.162 fichas com indicação expressa e 1.449 sem essa indicação. A vigência em determinada data depende também do ato modificador e das cláusulas de produção de efeitos. Veja os [casos com vigência documentada](auditoria/vigencia-documentada.md).

As [portarias institucionais](auditoria/portarias-institucionais/) e as [portarias históricas de consolidação](auditoria/consolidacao/) acrescentam 25 atos que estavam fora dessas nove listagens. O [cruzamento com o Estoque Regulatório oficial](auditoria/estoque-regulatorio/conferencia.md) cobre as 155 referências da edição de 8 de setembro de 2026.

A [conferência individual](auditoria/conferencia-individual.jsonl) registra a fonte por ficha. Para as diferenças de extração e seleção de documentos, consulte a [reconciliação](auditoria/reconciliacao/), inclusive as 14 resoluções cuja ficha oferece uma justificativa regulatória separada. Os [23 originais digitalizados](auditoria/ocr/originais.json) permitem verificar as transcrições por OCR. A [Resolução 175 e seus anexos](anexos/resolucao-175/) incluem o PDF consolidado com a atualização 247 e os documentos avulsos.

Os [nove ofícios conferidos com os documentos principais](auditoria/reconciliacao/oficios-e-anexos.json) também têm os PDFs oficiais arquivados.

## Manutenção diária das nove séries oficiais

Às 05h43 de Brasília, o [fluxo diário](.github/workflows/conferir.yml) percorre o catálogo da CVM. Uma nova ficha ou mudança no arquivo oficial atualiza o texto pesquisável em `acervo/` e preserva o original por SHA-256 em `anexos/manutencao/`. A conferência registra a publicação, o indicador de revogação, o ato revogador informado e as cláusulas temporais encontradas. Para aplicar uma regra em uma data específica, verifique o dispositivo, eventuais regras transitórias e os atos modificadores.

Cada atualização é relida na fonte antes do commit. Uma falha de coleta, colisão de identidade ou nova digitalização que exija revisão interrompe a publicação do lote. O GitHub Actions registra a falha e a próxima execução retoma da última edição publicada. O teste de integração usa uma fonte controlada e um remoto Git temporário. O [relatório geral](auditoria/resultado.json) e a [conferência por ficha](auditoria/conferencia-individual.jsonl) identificam a edição conferida.
