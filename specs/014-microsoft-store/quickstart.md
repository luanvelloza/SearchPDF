# Quickstart: validar a 014

Roteiro para conferir que o SearchPDF está pronto para a Store. Formatos nos contratos
([terminal](contracts/cli.md), [janela](contracts/janela.md),
[pacote e publicação](contracts/pacote-e-publicacao.md)) e em [data-model.md](data-model.md).

## Pré-requisitos

- Branch `feat/014-microsoft-store` e `uv sync --locked --all-extras`.
- Windows com WebView2, OCR em português e Microsoft Edge (testes da tela).
- **Modo de desenvolvedor** ligado, só para instalar o pacote de teste (itens 6 a 9).
- PDFs fictícios de `scripts/make_sample.py`. Nunca uma pasta real.
- Uma cópia de `%LOCALAPPDATA%\spdf` antes dos itens 6 a 9.

## 1. Suíte e regras de arquitetura

```powershell
uv run pytest
uv run lint-imports
uv run --group ui pytest -m ui
```

**Esperado:** tudo passa. No teste de ouro, só muda o que o [contrato](contracts/cli.md) descreve.

## 2. Nada legível (SC-002) e dados que não abrem (SC-003)

1. Com `SPDF_CACHE_DIR` e `SPDF_GUI_DIR` em pastas vazias, buscar pela janela e pelo terminal, com
   OCR, guardando o texto.
2. Procurar o termo, uma palavra de cada página, os nomes dos PDFs e as pastas em todos os arquivos,
   em UTF-8 e UTF-16, incluindo `-wal` e `janela\webview\`; fora só `erros\` e `logs\`.
3. Trocar um byte de um texto, do segredo e do histórico, e repetir a busca.
4. **Autor:** copiar os arquivos para outra conta do Windows e buscar com eles.

**Esperado:** zero ocorrências; em 3 e 4, resultado completo, com as páginas lidas de novo e nenhuma
mensagem técnica.

## 3. Desempenho (SC-005)

Medir a releitura de 10 mil páginas antes e depois da proteção.

**Esperado:** no máximo 2 s a mais. Medido em 2026-12-20: cerca de 0,1 s.

## 4. Guardar ou não guardar (SC-007)

| Situação | Esperado |
|---|---|
| Primeira busca com escaneadas, na janela | O aviso aparece antes de qualquer leitura |
| Fechar o aviso | Nada começa, nada é gravado |
| "Não guardar" | Mesmo resultado; `ocr-texto.sqlite3` não existe |
| Segunda busca, na janela ou no terminal | Sem aviso |
| Terminal, primeira vez | Pergunta uma vez; a resposta vale na janela |
| `spdf extract ... --ocr < NUL` | Não espera; avisa; não guarda; a escolha continua `ask` |
| Passar para "Não" com texto guardado | Oferece apagar |
| Preparar uma pasta com "Não" | Explica e oferece mudar; no terminal, código 2 |

## 5. Dados da versão anterior

1. Com a v0.11.0, criar `ocr-cache.sqlite3` e `historico.json` em pastas de teste.
2. Abrir a versão nova.
3. Repetir com o banco antigo aberto por outro processo.

**Esperado:** em 2, o banco, o `-wal` e o `-shm` somem, o histórico continua na janela, e o aviso
aparece uma vez. Em 3, a busca funciona, e a limpeza termina na próxima abertura.

## 6. App instalado (FR-001 a FR-008)

```powershell
uv run python scripts/build_msix.py
Add-AppxPackage -Register build\msix\pacote\AppxManifest.xml
```

1. Abrir pelo menu Iniciar; conferir ícone, título e tema claro e escuro.
2. Num terminal novo: `spdf --version`, `spdf gui`, e uma busca com `--ocr -w 2`.
3. Conferir que `%LOCALAPPDATA%\spdf` e `%APPDATA%\spdf` não mudaram (hash de antes e depois).
4. Atualizar para um pacote de versão maior e conferir preferências, histórico e texto guardado.

**Esperado:** "Microsoft Store" no `--version`; todos os dados em `LocalState\spdf\`.

## 7. Mesmo resultado (SC-006)

A mesma busca no app instalado, no executável do `.zip` e no uv.

**Esperado:** os mesmos PDFs e o mesmo relatório, fora a data e a duração.

## 8. Abrir e fechar 50 vezes (SC-009)

Com o app instalado: 25 aberturas pelo menu Iniciar e 25 pelo `spdf gui`.

**Esperado:** 50 com título e 50 fechadas. Qualquer falha fica registrada e é investigada antes do
envio ([R13](research.md#r13-a-janela-que-não-fechou-no-teste)).

## 9. Desinstalar (SC-004)

```powershell
Get-AppxPackage SearchPDF.Teste | Remove-AppxPackage
```

Fazer com e sem os dados de outra forma de instalação no perfil.

**Esperado:** a pasta do pacote some; os dados da outra forma e os resultados gerados ficam idênticos.

## 10. Privacidade (SC-008)

1. Conferir as quatro opções do WebView2 na janela aberta
   ([contrato](contracts/janela.md#6-webview2)).
2. Com o Wi-Fi e o cabo desligados, buscar, revisar e extrair.
3. Preencher a tabela "afirmação da política → como foi conferida".
4. Abrir os links da política e do projeto pelas Preferências.
5. Provocar um erro no meio de uma busca com OCR e conferir que o registro não tem o texto das páginas.
6. Procurar "nada é enviado" na janela, no README, nos guias e nos textos da Store (FR-022).

**Esperado:** tudo funciona sem internet, menos os links; nenhuma afirmação sem conferência;
nenhuma promessa além da do FR-019.

## 11. Só o autor

- O mesmo pacote num Windows 10 22H2 ([R14](research.md#r14-versão-mínima-do-windows)).
- Windows App Certification Kit no pacote: sem reprovação.
- Uma pessoa instala pelo README sem conta no GitHub (SC-011).
- Uma pessoa nova vai da instalação à primeira busca em até 3 minutos (SC-001).
- Roteiro de publicação até o público geral (SC-010).
