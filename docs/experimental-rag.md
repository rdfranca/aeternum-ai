# RAG experimental com acervo privado

Permite testar na interface os registros de O Livro dos Espíritos já lidos por IA e sem pendências. **Nenhum foi aprovado por revisão humana.** Uso local; não é produção.

O repositório contém só código, documentação e hashes. O acervo fica no computador do mantenedor, em `acervo-privado/`, pasta ignorada pelo Git.

## Executar no Windows (PowerShell)
Requisitos: Python 3.11+, Git e [Ollama](https://ollama.com/download/windows) aberto. Nenhum pacote Python extra.

```powershell
ollama pull bge-m3
ollama pull qwen3:4b-instruct
mkdir acervo-privado
copy "$HOME\Downloads\acervo-experimental.jsonl" acervo-privado\
python -m src.aeternum.experimental check --experimental acervo-privado\acervo-experimental.jsonl
python -m src.aeternum.web --experimental acervo-privado\acervo-experimental.jsonl --ollama-model qwen3:4b-instruct
```

Abra http://127.0.0.1:8000. `Ctrl+C` encerra.

- `bge-m3` faz a busca; `qwen3:4b-instruct` redige. A tag `qwen3:4b`, sem `-instruct`, é a variante *thinking*: mais lenta e não recomendada aqui.
- Computador fraco: troque por `qwen3:1.7b` (qualidade menor) ou omita `--ollama-model` para ver só os trechos encontrados, sem redação.
- `check` mede a busca com as perguntas de `data/experimental_eval.json` e sugere o valor de `--min-score`. O padrão, 0.45, é uma estimativa ainda não calibrada com o modelo real.
- O índice (ids, hashes e vetores) é salvo ao lado do acervo e refeito se o acervo ou o modelo mudar.

## Admissão
Um registro só entra se cumprir tudo:
1. `editorial_status` `ai_compared` ou `human_approved`; `auto_checked`, `needs_human` e `pending` ficam fora.
2. Nenhuma nota de curadoria moderada ou grave e nenhum bloqueio além da falta de aprovação humana.
3. Hashes de texto e de notas conferidos por recálculo.
4. Impressão digital igual à de `data/experimental_manifest.json`. Alterar o acervo exige atualizar o manifesto, em commit revisável: `python -m src.aeternum.experimental manifest PASTA_DE_CURADORIA`.

`rag_release` continua `false` para todos eles: este modo é uma exceção de teste decidida pelo mantenedor, não uma liberação. O bloqueio de `vector_search.corpus_profile` não mudou, e os modos sintético e piloto funcionam como antes.

## Como responde
1. **Triagem.** Risco de suicídio, violência e saudações têm resposta fixa, sem busca nem modelo.
2. **Busca.** Cada pergunta com sua resposta e cada parágrafo de Kardec tem um vetor. Citar um número ("questão 23") busca direto; se ela não estiver no acervo, a interface diz isso. Continuações ("e por quê?") usam a pergunta anterior.
3. **Abstenção.** Abaixo do corte, o modelo não é chamado.
4. **Redação.** O modelo recebe os trechos com o papel de cada um (pergunta, resposta, comentário de Kardec) e as notas de curadoria.
5. **Verificação.** São recusadas: fonte ou questão não fornecida, citação entre aspas que não existe nas fontes, apresentação como espírito ou médium e atribuição de sofrimento a vidas passadas. Há uma nova tentativa; se falhar, a tela mostra só os trechos.
6. **Conferência.** Cada fonte abre com texto literal, página, edição, notas e link para o original francês.

## Limites
- A verificação não prova que cada frase decorre da fonte. Um modelo pequeno pode interpretar mal; confira os trechos.
- A triagem usa padrões de texto: pode deixar passar situações de risco ou reagir sem necessidade.
- Ainda não testado com modelos reais; os testes automatizados usam modelos simulados.
- O histórico (até três perguntas) existe só na página aberta. O servidor não grava conversas.

## Controles mantidos
Somente `127.0.0.1`, checagem de Host e Origin, CSP, limite de tamanho, sem registro de conversas, Ollama só em loopback, sem proxy, sem redirecionamento e sem modelos em nuvem.
