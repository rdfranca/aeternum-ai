# Aeternum
> Conhecimento que atravessa existências.

Projeto de inteligência artificial espírita, gratuito e de código aberto, idealizado por Rodrigo Allan de França. Base inicial: Allan Kardec; finalidade: estudo e acolhimento.

## Estado atual
Bootstrap técnico: estrutura, constituição, contrato de dados, cálculo de SHA-256 e testes locais. Ainda não contém obras doutrinárias, embeddings, modelo de linguagem nem respostas geradas. A busca lexical é somente uma linha de base para validar a ingestão.

## Requisitos
Python 3.11 ou superior. Nenhuma dependência externa nesta etapa.

## Executar localmente
No diretório raiz do repositório:
```bash
python -m unittest discover -s tests -v
python -m src.aeternum validate data/synthetic.jsonl
python -m src.aeternum search data/synthetic.jsonl "acolhimento"
```

O arquivo de exemplo é fictício e não deve ser usado em produção.
Para incorporar a primeira obra, verifique a edição, a origem e a autorização de redistribuição e prepare um JSONL separado seguindo data/README.md. Não publique material sem autorização nem dados pessoais.

## Modo experimental
Busca semântica e respostas com fontes sobre um acervo privado, ainda sem aprovação humana, somente no computador local: [docs/experimental-rag.md](docs/experimental-rag.md).

## Estrutura
- docs/: constituição e arquitetura.
- data/: contrato do corpus e amostra fictícia.
- src/aeternum/: validação e recuperação lexical.
- prompts/: minuta inicial de comportamento.
- tests/: testes automatizados.

## Próximas etapas
1. Definir fonte e edição autorizadas de O Livro dos Espíritos.
2. Extrair questões, preservar metadados e verificar integridade do arquivo original.
3. Implementar embeddings e recuperação semântica.
4. Integrar um modelo de linguagem substituível com referências.
5. Avaliar respostas doutrinárias e acolhimento antes de publicar.

A IA não se apresenta como espírito ou médium. Não substitui atendimento profissional. A licença do código não transfere direitos sobre acervos, traduções ou modelos de terceiros.
