# Quickstart: validar o `spdf extract`

**Feature**: [spec.md](spec.md) | **Contratos**: [cli-extract.md](contracts/cli-extract.md), [relatorio-csv.md](contracts/relatorio-csv.md)

Roteiro para provar, de ponta a ponta, que a funcionalidade 001 funciona. Os comandos são para **PowerShell**, na raiz do repositório.

---

## Pré-requisitos

- Windows 10/11 com Python 3.14 (ou ≥ 3.12).
- Para o cenário Q8: uma pasta sincronizada pelo OneDrive.

## Preparação

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\spdf --version          # deve imprimir: spdf <versão>
```

## Testes automatizados

```powershell
.venv\Scripts\python -m pytest                       # unidade + integração + arquitetura
.venv\Scripts\python -m pytest tests\integration     # inclui o teste de integridade da entrada
.venv\Scripts\lint-imports                           # regras de dependência (ARQUITETURA §4)
.venv\Scripts\python -m pytest tests\benchmark -s    # mostra páginas/s (não bloqueia)
```

**Esperado:** tudo verde; `lint-imports` com todos os contratos `KEPT`.

## Massa de teste manual

O script de apoio `scripts/make_sample.py` (criado nas tarefas) gera uma árvore como a do RH:

```powershell
.venv\Scripts\python scripts\make_sample.py C:\spdf-teste\RH
```

Ela tem:
- subpastas `ano\mês\tipo`;
- "MARIA JOSÉ DA SILVA" em páginas conhecidas, inclusive com o nome quebrado em linha;
- nomes de arquivo repetidos em pastas diferentes;
- um PDF com senha, um corrompido e um sem texto;
- uma pasta `backup`;
- um caminho com mais de 260 caracteres.

O script também imprime as páginas esperadas.

Guarde o hash da entrada antes dos cenários:

```powershell
$antes = Get-ChildItem C:\spdf-teste\RH -Recurse -File | Get-FileHash | Select-Object Path, Hash
```

---

## Cenários

Em todos: `cd C:\spdf-teste` antes de executar.

### Q1 — Extração básica (US1)

```powershell
spdf extract -t "maria jose" -i .\RH -o .\saida
$LASTEXITCODE
```

**Esperado:**
- código `3`, porque a massa contém PDFs com senha e corrompido (sem eles, seria `0`);
- `.\saida\spdf_maria-jose_<data-hora>\` com todos os PDFs diretamente nela, sem subpastas, cada um chamado `<nome original>-maria-jose.pdf`;
- os dois `folha.pdf` de pastas diferentes geram `folha-maria-jose.pdf` (o de caminho menor na ordem) e `folha-maria-jose (2).pdf`, e o relatório indica a origem de cada um;
- cada PDF gerado com **só** as páginas esperadas, na ordem original;
- o nome quebrado em linha também foi encontrado;
- o resumo lista os 2 PDFs não verificados com o motivo e informa as páginas sem texto.

### Q2 — Saída dentro da entrada é recusada (US1, cenário 4)

```powershell
cd C:\spdf-teste\RH
spdf extract -t "maria"                         ; $LASTEXITCODE
spdf extract -t "maria" -o ..\RH\x              ; $LASTEXITCODE
spdf extract -t "maria" -o "C:\SPDF-TESTE\rh\"  ; $LASTEXITCODE
```

**Esperado:** os três terminam com código `2` e a mensagem de "somente leitura"; nada é criado em `RH`.

### Q3 — Simulação e relatório (US2)

```powershell
spdf extract -t "maria jose" -i .\RH -o .\saida --dry-run ; $LASTEXITCODE
```

**Esperado:** uma tabela com os arquivos e páginas, nenhuma pasta nova em `.\saida` e o mesmo código do Q1.

Depois, abra `relatorio.csv` (do Q1) com duplo clique no Excel:
- colunas separadas e acentos corretos;
- uma linha por página;
- linhas `não verificado: ...` para o PDF com senha e o corrompido.

### Q4 — Nada encontrado

```powershell
spdf extract -t "termo que nao existe" -i .\RH -o .\saida ; $LASTEXITCODE
```

**Esperado:** "Nenhuma página encontrada", nenhuma pasta nova e código `3` (por causa dos PDFs com falha). Numa entrada sem falhas, seria `1`.

### Q5 — Refinamentos (US3)

| Comando | Esperado |
|---|---|
| `spdf extract -t "maria jose" -i .\RH -o .\saida -n` | Só os PDFs na raiz de `RH` |
| `spdf extract -t "maria jose" -i .\RH -o .\saida --include "*2025*" --exclude "*backup*"` | Só 2025, sem a pasta `backup` |
| `spdf extract -t "Maria Jose" -i .\RH -o .\saida --exact` | Não encontra "MARIA JOSÉ" |
| `spdf extract -t "\d{3}\.\d{3}\.\d{3}-\d{2}" -i .\RH -o .\saida --regex` | Todas as páginas com CPF, em arquivos `<nome>-regex.pdf` |
| `spdf extract -t "maria jose" -i .\RH -o .\saida --per-page` | Um PDF de 1 página por ocorrência (`<nome>-maria-jose-pNNN.pdf`) || `spdf extract -t "a" -t "b"` | Código `2`, "apenas um `--target`" |
| `spdf extract -t "x" --exact --regex` | Código `2` |

### Q6 — Nunca sobrescrever

Rode o Q1 duas vezes no mesmo minuto.

**Esperado:** a segunda pasta recebe o sufixo ` (2)`; a primeira continua intacta. Dentro das duas, a numeração dos nomes repetidos é idêntica.

### Q7 — Interrupção

Rode o Q1 sobre uma massa grande e pressione **Ctrl+C** no meio.

**Esperado:**
- o processamento para em poucos segundos;
- o resumo diz "Execução interrompida";
- os PDFs já gerados abrem normalmente;
- código `3`.

### Q8 — OneDrive (manual, validação do research R5)

1. Copie a massa de teste para uma pasta do OneDrive e espere sincronizar.
2. Botão direito na pasta → **Liberar espaço**. Os arquivos ficam com o ícone ☁️.
3. `spdf extract -t "maria jose" -i "<pasta no OneDrive>" -o C:\spdf-teste\saida --skip-cloud`
   - **Esperado:** "N PDFs só na nuvem serão pulados"; nada é baixado (os ícones continuam ☁️); os arquivos aparecem como não verificados; código `3`.
4. Repita **sem** `--skip-cloud`.
   - **Esperado:** aviso "N PDFs ... serão baixados (X MB)"; os ícones mudam para baixado; os resultados são iguais aos do Q1.

### Q9 — Integridade da entrada (SC-001)

Depois de todos os cenários acima:

```powershell
$depois = Get-ChildItem C:\spdf-teste\RH -Recurse -File | Get-FileHash | Select-Object Path, Hash
Compare-Object $antes $depois -Property Path, Hash      # não deve imprimir nada
```

**Esperado:** nenhuma diferença; nenhum arquivo novo dentro de `RH`.

### Q10 — Desempenho (SC-005)

```powershell
Measure-Command { spdf extract -t "maria jose" -i <pasta grande real ou sintética> -o C:\spdf-teste\saida -q }
```

**Esperado:** cerca de 10 mil PDFs / 1 milhão de páginas locais em **≤ 30 min**. A medição da pesquisa indica alguns minutos.
