# Extração piloto do PDF — perfil Livris v1

Fonte de referência consultada localmente: O Livro dos Espíritos, tradução de Guillon Ribeiro, edição digital Livris, 561 páginas, disponível em https://livris.com.br/livros/o-livro-dos-espiritos/. A fonte distingue o texto em domínio público da edição digital protegida. Não publicar o PDF, sua composição, notas editoriais nem o resultado extraído sem a devida verificação. Apenas o código e estatísticas do piloto integram o repositório.

Instalar a dependência opcional e executar localmente:

```bash
python -m pip install -r requirements-pdf.txt
python -m src.aeternum.extract_pdf caminho/obra.pdf --first-page 59 --last-page 539 \
  --first 1 --last 1019 --skip 1011 --output caminho/privado/candidatos.json
```

O perfil é específico ao layout observado; outros PDFs devem ter parâmetros e regras validados. O arquivo candidato preserva linhas do corpo em ordem geométrica, número do item, páginas, cabeçalho detectado e hipótese de papel (pergunta, resposta, subquestão, comentário ou texto corrido). Linhas de corpo não atribuídas ficam em uma lista à parte. O agrupamento é por sequência esperada, com números internos inventariados, não uma validação semântica. Notas em corpo pequeno, cabeçalhos e rodapés são excluídos nesta fase; a introdução e a conclusão estão fora do intervalo. A hifenização de fim de linha permanece como observada. Não há garantia de que o texto esteja completo ou que a classificação das linhas esteja correta.

Antes da ingestão definitiva: cotejar com edição autorizada e original francês; conferir todas as transições, subquestões, comentários, ensaios numerados e notas; avaliar a situação dos direitos da edição específica; produzir Markdown revisado para o importador. Não confundir candidatos identificados com registros validados.

Resultado da execução piloto privada: 1.018 itens numerados, 14 números internos descartados como delimitadores de questão (mantidos no texto), páginas 59–539, lacuna explícita 1011 e 122 linhas de corpo não atribuídas, preservadas para revisão. Nenhum conteúdo doutrinário foi incluído no PR.
