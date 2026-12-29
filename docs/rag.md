# RAG — geração com referências (ambiente de testes)

O módulo integra a recuperação vetorial à geração. Recupera top K, carrega somente registros sintéticos verificados contra o índice, limita o contexto, exige resposta estruturada e valida os IDs citados. Quando não há evidências, não chama o gerador. Uma saída inválida é rejeitada.

- **extractive-demo:** retorno literal de uma evidência sintética para verificar o pipeline; não é um LLM.
- **ollama-local:** adaptador para modelo instalado localmente, via endpoint HTTP fixo em loopback, sem proxy/redirect e usando JSON Schema. Não baixa o modelo e não executa comandos de instalação. Consulte [Structured outputs — Ollama](https://docs.ollama.com/capabilities/structured-outputs).

## Demonstração local, sem modelo
```bash
python -m src.aeternum.vector_search index data/synthetic.jsonl indice-teste.json
python -m src.aeternum.rag data/synthetic.jsonl indice-teste.json "acolhimento"
```

## Testar com modelo local preparado
Com Ollama já instalado e rodando e uma tag de modelo local instalada:
```bash
python -m src.aeternum.rag data/synthetic.jsonl indice-teste.json "acolhimento" --ollama-model TAG_DO_MODELO_LOCAL
```
Use uma tag verificadamente local, não uma variante cloud. Para recuperação neural, gere o índice e consulte com os mesmos parâmetros --model-dir e --model-revision descritos em vector-search.md.

A validação atual garante que a referência efetivamente pertence aos contextos recuperados, e não a correção semântica de todas as afirmações. O componente precisa de avaliação de groundedness, abstenção e segurança com um modelo real. No ambiente de desenvolvimento não havia Ollama nem pesos neurais; apenas a demonstração extrativa e a interface Ollama simulada foram testadas nesta fase.

O corpus doutrinário real continua bloqueado por padrão. Não usar este módulo para orientar pessoas em produção.

## Ajuste após teste real no PC
O teste do mantenedor com Qwen3 0.6B retornou IDs de citações inválidos/ausentes (diagnóstico de validação). O adaptador agora cria um schema com enumeração dinâmica dos IDs permitidos, explicita-os na entrada, solicita think=false em modelos Qwen3 e tenta corrigir uma saída rejeitada apenas uma vez. O validador final continua obrigatório. O baseline lexical também exige pelo menos um termo informativo real em comum, em vez de aceitar uma colisão de hash ou coincidências apenas de palavras funcionais. Uma pergunta fora do corpus sintético deve se abster. A correção foi testada com transportes simulados; o reteste no modelo real do mantenedor é necessário.
