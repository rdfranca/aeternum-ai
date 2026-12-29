# Corpus
Um objeto JSON por linha, UTF-8. Campos obrigatórios:
- id: identificador estável e único.
- work, author, edition, language, locator: obra, autor, edição, idioma e referência interna (questão, capítulo ou item).
- translator: tradutor quando aplicável; null para original.
- source: URL ou identificação verificável da origem.
- rights: public_domain, authorized, ou synthetic (somente testes). Registrar a documentação da autorização fora do registro quando necessário.
- text: texto da própria fonte, sem inventar trechos.
- record_sha256: opcional; quando informado, deve coincidir com o hash calculado sobre todos os campos restantes em JSON canônico UTF-8, com chaves ordenadas e sem espaços de formatação.

synthetic.jsonl contém somente frases fictícias de teste, não atribuídas a Kardec.
