# Ingestão — O Livro dos Espíritos

## Etapas
1. Obter arquivo de edição autorizada e documentar sua proveniência; não editar o original.
2. Extrair o texto (OCR/PDF/HTML), conferir com a edição e delimitar manualmente os números das questões. A extração automática de PDF/OCR ainda não faz parte deste módulo.
3. Importar a transcrição revisada em JSONL, verificar numeração e gerar manifesto.
4. Revisar conteúdo antes de publicação e só então indexar.

Fonte candidata para cotejo histórico: [Allan Kardec, Le Livre des Esprits, 2ª edição, Didier, Paris, 1860](https://fr.wikisource.org/wiki/Le_Livre_des_Esprits). A transcrição digital deve ser conferida com o fac-símile, com registro da revisão da página e das condições de reutilização. A tradução portuguesa ainda precisa ser selecionada e documentada. Nenhuma obra real está incluída neste PR.

## Formato intermediário
UTF-8, uma seção por questão principal. Incluir pergunta, resposta, subquestões e comentários pertinentes, mantendo separação e texto editorial original, sem adicionar headings dentro do bloco. Não incluir introdução ou conclusão na questão adjacente: serão registros próprios em módulo posterior. Exemplo exclusivamente fictício:

```markdown
## Questão 1
Pergunta fictícia de teste.
Resposta fictícia de teste.
## Questão 2
Outro texto fictício.
```

Metadados JSON com os campos exatos:
```json
{
  "work": "Amostra fictícia",
  "author": "Equipe de teste",
  "edition": "0.1",
  "edition_id": "fixture-pt",
  "language": "pt-BR",
  "translator": null,
  "source": "fixture interna",
  "source_revision": "v1",
  "rights": "synthetic",
  "rights_evidence": "exemplo sem obra real"
}
```

Em produção, confirmar se o material pode ser reutilizado e documentar a evidência; o campo não substitui verificação humana. Use identificador distinto por edição e tradução. A numeração esperada e eventuais lacunas devem ser verificadas na edição de referência, nunca corrigidas automaticamente.

```bash
python -m src.aeternum.ingest_questions --source original.txt --normalized revisado.md --metadata metadados.json --first 1 --last 2 --output questoes.jsonl --manifest manifesto.json
python -m src.aeternum validate questoes.jsonl
```

`--skip N` explícito e repetível permite lacunas comprovadas na edição. O manifesto registra hashes SHA-256 do arquivo original, da transcrição normalizada e de cada registro. Eles detectam mudanças quando comparados com uma referência conhecida, mas não provam por si sós autoria, precisão doutrinária ou direito de uso.
