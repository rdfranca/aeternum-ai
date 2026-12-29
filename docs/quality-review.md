# Qualidade e revisão dos candidatos — primeira rodada

O perfil anterior classificava algumas palavras do comentário como resposta porque o PDF armazenava partes de uma linha visual como fragmentos independentes. A versão revisada reúne fragmentos da mesma linha e considera abertura/fechamento de aspas na classificação provisória. Não é uma garantia de atribuição correta.

## Revisão piloto
1. Regerar os candidatos localmente com o extrator.
2. Gerar relatório somente de números, páginas, hashes e sinais de revisão:
```bash
python -m src.aeternum.audit_candidates caminho/privado/candidatos.json --first 1 --last 16 --output caminho/privado/auditoria.json
```
3. Cotejar os itens com a edição escolhida e o original francês, incluindo notas, subquestões e comentários. Corrigir hifenização e limites de parágrafo somente quando comprovados.
4. Documentar revisores, edição, decisão sobre direitos e eventuais diferenças numa futura etapa de aprovação. O relatório não aprova registros e não é um corpus.
5. Produzir Markdown revisado, usar ingest_questions e validar os hashes antes de indexar.

## Resultado local
Após a correção foram novamente identificados 1.018 itens. A faixa piloto (1–16, páginas 59–65) possui 16 candidatos; todos contêm pelo menos uma linha candidata a resposta. Ainda há 3 linhas de corpo não atribuídas na faixa e as notas tipográficas foram excluídas pelo perfil. Todos os itens permanecem pendentes de revisão humana e de decisão de direitos. Nenhum texto da edição foi incluído no GitHub.

O hash de um candidato vincula a revisão àquele conteúdo e segmentação específicos; uma nova extração ou correção gera novo hash. Este módulo só inventaria os candidatos, não implementa uma aprovação autenticada.
