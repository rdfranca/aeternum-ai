# Fontes doutrinárias — O Livro dos Espíritos

Decisão do mantenedor: usar o texto francês histórico como referência de autoridade editorial e a tradução de Ery Lopes como base inicial em português. A referência primária escolhida é a 12ª edição francesa, Didier et Cie, Paris, 1864, cuja ficha está no [catálogo da Biblioteca Nacional da França](https://catalogue.bnf.fr/ark:/12148/cb30010962m). A tradução escolhida utiliza a 10ª edição de 1863; diferenças entre as duas não devem ser apagadas nem misturadas. A conferência integral com a 12ª edição ainda está pendente.

A ficha de proveniência está em `data/sources/kardec-spirits-ery-v49.json`. O PDF em português foi obtido em uma cópia pública da edição Luz Espírita v4.9, datada de 27/02/2024. A página 2 declara autorização para reproduzir a tradução, solicitando preservação da fidelidade textual. Isso não equivale à licença MIT do código nem à validação da edição ou da extração. Preservar créditos, notas de tradução e distinção entre original e material editorial. Não republicar o PDF ou o corpus antes da conferência.

## Extração reproduzível (Windows PowerShell)

Na raiz do repositório:

```powershell
$dir = Join-Path $HOME "aeternum-private"
New-Item -ItemType Directory -Force $dir | Out-Null
$pdf = Join-Path $dir "livro-espiritos-ery-v49.pdf"
Invoke-WebRequest -Uri "https://www.juventudeespirita.com.br/wp-content/uploads/2024/04/O_livro_dos_espiritos.pdf" -OutFile $pdf
Get-FileHash $pdf -Algorithm SHA256
python -m pip install -r requirements-pdf.txt
python -m src.aeternum.extract_ery $pdf --output (Join-Path $dir "ery-candidatos.json")
python -m src.aeternum.audit_candidates (Join-Path $dir "ery-candidatos.json") --first 1 --last 1019 --output (Join-Path $dir "ery-auditoria.json")
```

SHA-256 esperado: `46c032099e35cfceb300084421a6fbe6b5b1ce3633d744c1abadf96d8e332a15`. O extrator recusa outra edição ou versão. Arquivos de saída não são sobrescritos. Manter os resultados privados, fora do repositório.

## Resultado verificado nesta edição

- 477 páginas; o intervalo de itens numerados é 59–457.
- 1.019 itens consecutivos, não necessariamente perguntas; subquestões são preservadas no item.
- 933 linhas auxiliares (cabeçalhos, títulos, notas e texto em fonte menor) e 43 linhas de corpo não atribuídas foram preservadas separadamente.
- O item 1011 tem numeração atribuída pelo tradutor e marcador de nota sobrescrito. O marcador é mantido nos spans originais, mas não interfere no reconhecimento da âncora. A nota explicativa está no PDF; não presumir que essa numeração exista na edição francesa de 1864.
- Todas as linhas textuais não vazias no intervalo são contabilizadas. Isso não garante ordem visual, completude de gráficos, acurácia do PDF ou separação de papéis editoriais. A introdução e a conclusão estão fora da extração atual.
- 0 itens aprovados. O relatório automático inventaria candidatos, não faz revisão doutrinária ou jurídica.

A classificação de papéis e o agrupamento são provisórios. Os spans, tamanhos, fontes, posições e páginas ficam preservados para conferência. A próxima etapa deve produzir registros revisados e relacionar as versões com a referência original. Somente então liberar recuperação de um acervo maior; este PR não altera os controles do piloto nem publica conteúdo da obra.
