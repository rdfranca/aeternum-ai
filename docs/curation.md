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
python -m src.aeternum.curate_ery show --first 101 --last 150 --out PASTA
python -m src.aeternum.curate_ery build --pdf ery.pdf --out PASTA
python -m src.aeternum.curate_ery approve --item 1 --reviewer "Nome" --date AAAA-MM-DD --out PASTA
```
`prepare` precisa de PyMuPDF e do Tesseract com o idioma `fra`, para páginas do fac-símile sem texto (versos em branco são ignorados). Lotes de 50; o último tem 19. Para retomar, basta a pasta:

| Arquivo | Conteúdo |
|---|---|
| `revisoes/ia/lote-NN.json` | leituras de IA e suas notas de curadoria |
| `revisoes/humanas/lote-NN.json` | aprovações, criadas só pelo comando `approve` |
| `revisoes/decisoes.json` | âncoras manuais no francês e autoria das notas de rodapé |
| `jsonl/lote-NN.jsonl`, `jsonl/paragrafos-sem-numero.jsonl` | acervo completo, com qualquer status |
| `liberados-rag.jsonl` | somente registros liberados; vazio até haver aprovações |

O programa recusa revisões de IA na pasta humana e vice-versa. `build --batch N` regenera só um lote e não atualiza `liberados-rag.jsonl`.

## Regras
- **Autoria pela cor**, convenção declarada na nota 10 da edição: preto, pergunta ou texto de Kardec; azul, resposta; cinza, comentário. As aspas não são usadas.
- **Texto intocado.** A única diferença é a junção de linhas. O programa compara os caracteres com a extração original e falha se algo sumir ou surgir. Erros da própria edição são registrados, nunca corrigidos.
- **Marcadores de nota** saem de `text` e ficam em `note_refs`, com a posição; o conteúdo vai para `notes`, com autoria.
- **Exceções** ficam em `corrections`: assinatura da questão 495 (descartada como nota) e título "CAPÍTULO XI" (anexado à questão 872).

## Registro
Questões são geradas por `ingest_questions`; parágrafos de Kardec sem número têm registro próprio (`record_type: unnumbered_paragraph`, id `…-pPPPP-N`, com `precedes_question` e sem `question_number`), pois o importador só aceita questões. Ambos recebem `page_start`, `page_end`, `book`, `chapter`, `section`, `segments`, `notes`, `numbering`, `candidate_sha256`, `content_sha256`, `curation_notes`, `curation_sha256`, `rag_release`, `editorial_status` e `original_reference`, e continuam válidos em `python -m src.aeternum validate`.

`notes` são as notas de rodapé da obra; `curation_notes`, as observações desta revisão. Não confundir.

### `curation_notes`
| Campo | Valores |
|---|---|
| `type` | `divergencia_de_sentido`, `diferenca_de_redacao`, `erro_tipografico`, `estrutura` |
| `severity` | `informativa`, `leve`, `moderada` (altera nuance ou referente), `grave` (o texto afirma o contrário ou outra doutrina) |
| `hypothesis` | `possivel_erro_de_traducao`, `escolha_de_traducao`, `possivel_variante_de_edicao`, `indeterminada`, `nao_se_aplica` |
| `edition_check` | `pendente_10a_edicao`, `10a_igual_a_12a`, `10a_difere_da_12a`, `nao_se_aplica` |
| `passage` | trecho literal do português; o programa falha se não existir no registro |
| `french_reference` | edição, SHA-256, trecho, página do PDF e se foi lido em `ocr` ou `facsimile`; obrigatório em divergências, e a página precisa pertencer ao item |

`hypothesis` é a leitura atual; `edition_check` diz se a 10ª edição, base da tradução, já a confirmou. Enquanto estiver pendente, nenhuma divergência é tratada como erro certo do tradutor.

## Validade das aprovações
Cada aprovação guarda dois hashes: `content_sha256` (texto) e `curation_sha256` (notas).

| Mudança | Efeito |
|---|---|
| Texto | leitura e aprovação caem; o registro volta a `pending` |
| Nota criada ou removida; tipo, gravidade, hipótese, conferência de edição, trecho, descrição ou citação francesa | aprovação cai; o registro vai a `needs_human` |
| Página, `ocr`/`facsimile`, id, espaços, maiúsculas ou ponto final | nada |

`record_sha256` inclui o hash do lote normalizado e muda quando um vizinho muda; por isso não serve de âncora para revisões.

## Liberação para o RAG
`rag_release.eligible` exige aprovação humana válida **e** nenhuma nota `grave`. Uma pessoa pode aprovar o registro como acervo fiel, mas a nota grave continua bloqueando. Para liberar, é preciso reclassificá-la, o que derruba a aprovação anterior e pede outra. A indexação futura deve usar só `liberados-rag.jsonl`. O RAG padrão recusa qualquer acervo real. Única exceção, para teste local e opcional: o [modo experimental](experimental-rag.md), que também aceita `ai_compared` sem pendências e não altera `rag_release`.

## Status
| Status | Significado |
|---|---|
| `pending` | texto mudou depois da revisão |
| `auto_checked` | só verificações automáticas; ninguém leu |
| `ai_compared` | lido por IA contra as duas fontes; não é aprovação |
| `needs_human` | nota moderada ou grave, caso estrutural ou aprovação invalidada |
| `human_approved` | decisão de pessoa identificada, com data |

O programa nunca atribui `human_approved` por conta própria. O comando `approve` é reservado a pessoas, mas não autentica quem o executa.

## Limites
- O francês é lido por OCR; divergências moderadas e graves são confirmadas na imagem.
- Sem a 10ª edição francesa não se distingue erro de tradução de variante entre edições.
- Introdução, Prolegômenos e Conclusão não são extraídos.
