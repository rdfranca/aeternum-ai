# Curadoria — O Livro dos Espíritos (Ery Lopes v4.9)

Módulo `src/aeternum/curate_ery.py`. Consome a saída de `extract_ery`, sem alterar o extrator, os prompts, o modelo ou os controles do RAG. Os resultados ficam em pasta privada, **fora do repositório**: o `.gitignore` não protege o corpus.

## Fontes
| Papel | Edição | SHA-256 |
|---|---|---|
| Português | Ery Lopes, v4.9, baseada na 10ª ed. francesa (1863) | `46c032099e35cfceb300084421a6fbe6b5b1ce3633d744c1abadf96d8e332a15` |
| Referência | 12ª ed., Didier, Paris, 1864 (Gallica, `bpt6k321436w`) | `6cb57a549f8b55875d27d70450d83907e87d03330359e741fd31892a9af9735f` |

A folha de rosto do fac-símile traz "DOUZIÈME ÉDITION" (o campo de título interno do PDF diz "2e édition" e está errado). Outros exemplares digitais datados de 1864 são da 11ª edição; não substituir. A Gallica pode gerar o PDF novamente com outro hash; nesse caso, conferir a folha de rosto antes de atualizar a constante.

## Etapas
```bash
python -m src.aeternum.curate_ery prepare candidatos.json --pdf ery.pdf --french bnf.pdf --decisions PASTA/revisoes/decisoes.json --out PASTA
python -m src.aeternum.curate_ery show --first 51 --last 100 --out PASTA
python -m src.aeternum.curate_ery build --pdf ery.pdf --out PASTA
python -m src.aeternum.curate_ery approve --item 1 --reviewer "Nome" --date AAAA-MM-DD --out PASTA
```
`prepare` precisa de PyMuPDF e do Tesseract com o idioma `fra` (12 páginas do fac-símile não têm texto). Lotes de 50; o último tem 19. Para retomar, basta a pasta: as leituras ficam em `revisoes/lote-NN.json`. `build --batch N` regenera só um lote, e o relatório cobre sempre os 1.019 itens.

## Regras
- **Autoria pela cor**, convenção declarada na nota 10 da edição: preto, pergunta ou texto de Kardec; azul, resposta; cinza, comentário. As aspas não são usadas.
- **Texto intocado.** A única diferença é a junção de linhas. O programa compara os caracteres com a extração original e falha se algo sumir ou surgir. Erros da própria edição são registrados, nunca corrigidos.
- **Marcadores de nota** saem de `text` e ficam em `note_refs`, com a posição; o conteúdo vai para `notes`, com autoria.
- **Exceções** ficam em `corrections`: assinatura da questão 495 (descartada como nota) e título "CAPÍTULO XI" (anexado à questão 872).

## Registro
Gerado por `ingest_questions` e ampliado com `page_start`, `page_end`, `book`, `chapter`, `section`, `segments`, `notes`, `numbering`, `candidate_sha256`, `content_sha256`, `editorial_status` e `original_reference`. Continua válido em `python -m src.aeternum validate`.

`record_sha256` inclui o hash do lote normalizado e muda quando um item vizinho muda. Por isso as revisões se prendem a `content_sha256`, que depende só do item. Se o conteúdo mudar, a revisão perde a validade e o item volta a `pending`.

## Status
| Status | Significado |
|---|---|
| `pending` | revisão anterior invalidada |
| `auto_checked` | só verificações automáticas; ninguém leu |
| `ai_compared` | texto lido por IA contra as duas fontes; não é aprovação |
| `needs_human` | dúvida ou divergência que pede decisão |
| `human_approved` | decisão de pessoa identificada, com data |

O programa nunca atribui `human_approved` por conta própria, e o comando `approve` é reservado a pessoas. Ele não autentica quem o executa.

## Limites
- O francês é lido por OCR; divergência de sentido deve ser confirmada na imagem.
- Sem a 10ª edição francesa não se distingue escolha de tradução de variante entre edições.
- Ficam fora dos itens, em `fora-dos-itens.json`, dois parágrafos de Kardec sem número (antes das questões 37 e 60). Introdução, Prolegômenos e Conclusão não são extraídos.
