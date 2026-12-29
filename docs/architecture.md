# Arquitetura inicial — v0.1

Fluxo planejado:
```text
Fonte autorizada → captura do original + SHA-256 → extração → validação
→ registros versionados → embeddings → índice vetorial → recuperação
→ LLM substituível → resposta com referências → avaliação
```

A implementação inicial cobre apenas o contrato de registros, seu hash e a recuperação lexical local, sem API nem chamadas externas.

Cada fonte original terá seu próprio SHA-256 (calculado sobre os bytes do arquivo). Cada registro normalizado terá também um hash calculado sobre sua representação JSON canônica. Hashes detectam alterações quando existe uma referência confiável anterior; sozinhos não provam autenticidade de uma edição. A publicação de manifestos versionados ou assinados é uma etapa futura.

Decisões: formatos portáveis, separação entre corpus, recuperação e geração, integração via contratos testáveis; sem preferência definitiva por provedor, modelo ou banco vetorial.
