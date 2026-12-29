# Recuperação vetorial — primeiro módulo

O Rag terá recuperação neural independente de banco ou fornecedor. Nesta fase, um índice JSON em disco e similaridade de cosseno são suficientes para testar o contrato em um corpus pequeno.

Dois provedores:
- **lexical-hash**: baseline determinístico via hash de tokens, funciona sem dependências. Não captura semântica, sinônimos nem contexto de forma confiável.
- **sentence-transformer-local**: adaptador para modelo neural local; considera a identidade e hash dos arquivos do modelo e não baixa pesos automaticamente. Modelo candidato: [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3), multilingue. Verificar licença e versão dos pesos escolhidos.

A execução atual está restrita a registros sintéticos. A aprovação do acervo real e a política de direitos serão gates em etapa posterior.

## Testar agora sem instalar
```bash
python -m src.aeternum.vector_search index data/synthetic.jsonl indice-teste.json
python -m src.aeternum.vector_search search data/synthetic.jsonl indice-teste.json "acolhimento"
```

O índice persiste apenas ID, hash e vetor. A consulta recebe referências do corpus verificado e rejeita índices incompatíveis ou desatualizados. A similaridade não representa probabilidade de acerto doutrinário.

## Teste neural local após obter modelo
```bash
python -m pip install -r requirements-embeddings.txt
python -m src.aeternum.vector_search --model-dir /caminho/modelo --model-revision BAAI/bge-m3@REVISAO index data/synthetic.jsonl indice-neural.json
python -m src.aeternum.vector_search --model-dir /caminho/modelo --model-revision BAAI/bge-m3@REVISAO search data/synthetic.jsonl indice-neural.json "acolhimento"
```
Substitua REVISAO pela revisão efetivamente baixada. O hash é aferido dos arquivos locais. Dependências opcionais precisam ser resolvidas e congeladas após teste real do modelo. Não publicar modelos, índices nem acervo sem examinar direitos.

Os testes exercitam o baseline e um adaptador neural simulado; ainda não houve inferência BGE-M3 real no ambiente de desenvolvimento, por falta de pesos e dependências. Não há integração com LLM nesta etapa.
