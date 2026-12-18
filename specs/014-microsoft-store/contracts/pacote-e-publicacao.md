# Contrato: pacote e publicação (014)

## 1. `scripts/build_msix.py`

| Comando | Resultado |
|---|---|
| `uv run python scripts/build_msix.py` | `build/msix/pacote\` e `SearchPDF-X.Y.Z-x64-teste.msix`, com a identidade de teste |
| `... --store` | `dist\SearchPDF-X.Y.Z-x64.msix` e `.sha256`, com a identidade do Partner Center |

- Parte do programa do `build_exe.py` (mesmos binários do `.zip`); só o `edition.json` muda.
- `--store` recusa: árvore com mudanças, commit sem a tag da versão, versão 0.x, identidade não
  preenchida ou a de teste.
- O pacote leva `LICENCAS.txt`, `licencas\`, todas as imagens e o `resources.pri`.
- Baixa as ferramentas da Microsoft uma vez e confere o SHA-256 antes de extrair (R2).

## 2. `packaging/msix/identity.toml`

`name`, `publisher` e `publisher_display_name`, exatamente como no Partner Center. São públicos, não
são segredo. Vazio até a reserva do nome.

## 3. Manifesto

| Item | Valor |
|---|---|
| Aplicativo | `SearchPDF` → `spdf-gui.exe` |
| Alias | `spdf.exe`, console |
| Idioma | `pt-BR` |
| Capacidade | só `runFullTrust` |
| Versão | `X.Y.Z.0` |

**Justificativa do `runFullTrust` para o envio:** "SearchPDF is a Win32 desktop app packaged as MSIX.
It reads PDF files from folders chosen by the user, writes the results to a folder chosen by the user
and offers a command-line tool through an execution alias."

## 4. Roteiro de publicação

`docs/PUBLICACAO.md`. Nenhum passo do autor é automático.

| # | Passo | Quem | Volta atrás? |
|---|---|---|---|
| 1 | Suíte, pacote de teste e quickstart aprovados | automático e autor | sim |
| 2 | Varredura do histórico | autor, com as ferramentas | sim |
| 3 | Conta no Partner Center | autor | **tipo e país não mudam** |
| 4 | Reserva do nome e `identity.toml` preenchido | autor | vence em 3 meses |
| 5 | Merge na `main` e tag `v1.0.0` | autor | — |
| 6 | Repositório público | autor | **não na prática** |
| 7 | GitHub Pages com a política | autor | sim |
| 8 | Pacote `--store` e envio para público **privado** | autor | sim |
| 9 | Teste do app instalado pela Store | autor | sim |
| 10 | Release com `.zip` e `.sha256` | autor | sim |
| 11 | Público geral | autor | **não volta a privado** |
| 12 | Link da Store no README | autor | sim |

A conta e a reserva vêm antes da tag porque o `identity.toml` faz parte do código da versão. A política
(7) vem antes do envio (8), que pede o endereço dela. O `.zip` (10) só sai depois do teste pela Store,
para as duas formas nascerem com a mesma versão.

**Se o teste privado pedir uma correção:** a tag publicada não é refeita. A correção sai como 1.0.1, e
essa passa a ser a primeira versão aberta ao público, nas duas formas.

## 5. GitHub Pages

Publica só `privacidade` e uma página inicial que aponta para o repositório. Os outros arquivos de
`docs/` ficam fora do site.
