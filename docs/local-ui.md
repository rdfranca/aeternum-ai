# Interface local do Aeternum — demonstração

Requisitos: Python 3.11+; sem dependências extras para o modo extrativo. Na raiz do projeto:

```bash
python -m src.aeternum.web
```

Abra http://127.0.0.1:8000 e clique em uma consulta de teste. O índice sintético é construído em memória no início. A conversa não tem histórico persistente e as respostas são extrativas, não geração neural. Recomeçar a página inicia outra visualização.

## Com LLM local preparado
Instale o Ollama no computador pessoal pela fonte oficial, obtenha a tag do modelo local desejado e confirme a inicialização do serviço. Exemplo (Qwen3 8B):

```bash
ollama pull qwen3:8b
python -m src.aeternum.web --ollama-model qwen3:8b
```

A interface indica quando foi selecionado o LLM local. Se o serviço estiver indisponível, apresenta erro; não muda silenciosamente para o modo extrativo. A recuperação ainda é lexical por padrão. Para recuperação neural local, informe também --model-dir e --model-revision.

Acesso limitado a loopback; proteção básica contra requisições de outra origem; sem armazenamento persistente de conversas. Não expor este servidor de demonstração à internet. Corpus fictício obrigatório. A execução real dos modelos ainda precisa ser validada no computador do mantenedor. Não é atendimento doutrinário nem produção.

Os testes de HTTP passaram; não foi possível executar a verificação visual automatizada neste ambiente porque o executável Chromium estava incompleto. Validar a interface visualmente no PC antes de considerar pronta.
