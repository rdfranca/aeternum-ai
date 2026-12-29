# Piloto doutrinário — questões 1–3

O piloto usa três sínteses próprias em português da obra original francesa, *Le Livre des Esprits*, segunda edição, Didier, Paris, 1860. Fonte consultada: https://fr.wikisource.org/wiki/Le_Livre_des_Esprits/Texte_entier (seção Dieu et l'infini, consultada em 29/12/2026). A obra de 1860 é de domínio público. O texto incluído é uma síntese de trabalho, não uma transcrição de Guillon Ribeiro ou de outra tradução/edição moderna. O acervo português completo continua pendente de curadoria e direitos.

Não são registros aprovados para produção. Os três itens têm hashes fixados no código e só são admitidos com opção explícita de piloto; quaisquer outros registros reais permanecem bloqueados. Não houve revisão doutrinária humana independente.

## Testar localmente
```powershell
python -m src.aeternum.web --pilot
```
Modo extrativo: testa referências, sem LLM.

Com Ollama local e modelo já instalado:
```powershell
python -m src.aeternum.web --pilot --ollama-model qwen3:0.6b
```
Abra http://127.0.0.1:8000 e pergunte "O que é Deus?". A interface deve mostrar uma referência à questão 1. O piloto possui uma lista explícita de perguntas equivalentes às três questões. Perguntas fora dessa cobertura, inclusive sobre provas da existência de Deus, retornam insuficiência sem chamar o LLM. Quando responde, a saída deve coincidir com a síntese da única fonte admitida, validada por identidade e hash. Isso é um controle temporário do piloto, não um verificador semântico geral; para o acervo maior será necessário avaliar busca semântica e suporte das afirmações. Testes locais usam gerador extrativo e transporte Ollama simulado; o mantenedor deve retestar o modelo real. O servidor não deve ser publicado na internet.
