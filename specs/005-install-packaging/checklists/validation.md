# Validação da 005 (instalação e empacotamento)

Resultados dos cenários do [quickstart](../quickstart.md). Data: 2026-12-08, máquina do
mantenedor (Windows 11, uv 0.13.13, Python 3.14.2).

## Q4. Instalação pelo Python (US1, SC-001) — T011

Instalado a partir do repositório local na branch (`git+file:///...@feat/005-install-packaging`,
commit `2cb821a`), em vez do GitHub, para não publicar a branch só para o teste. Pastas do uv
(`UV_TOOL_DIR`, `UV_TOOL_BIN_DIR`) e do `spdf` (`SPDF_CONFIG_DIR`, `SPDF_CACHE_DIR`) isoladas,
para não mexer no PATH nem nos dados reais.

| Passo | Resultado |
|---|---|
| 1. `uv tool install --python 3.14 "spdf[windows-ocr] @ git+...@feat/005-install-packaging"` | ✅ 1 comando, ~6 s; "Installed 1 executable: spdf". Versões dentro das faixas (ex.: typer 0.29.3, dentro de `>=0.29.2,<0.30`). Com a pasta fora do PATH, o uv avisou e sugeriu `uv tool update-shell` (FR-003) |
| 2. `spdf --version` em `C:\` | ✅ `spdf 0.8.0` (a versão vai para 0.9.0 na T045), sem "(executável)" |
| 3. `spdf ocr` | ✅ windows pronto (padrão); rapidocr com a dica nova ("Veja \"Motores de OCR\" no guia de instalação (INSTALACAO.md)."); sem a linha de outros motores |
| 4. `config set` e `ocr fill` numa pasta de exemplo (`make_sample.py --scanned 5`) | ✅ 10 páginas guardadas no cache; código 3 por causa dos 2 PDFs inválidos da amostra (esperado) |
| 5. Reinstalar com `--force` | ✅ o cache continua com as mesmas 10 páginas; a configuração continua |
| 6. `uv tool uninstall spdf` | ✅ o executável some da pasta do uv; a pasta do cache continua |
| 7. `--python 3.12` | ✅ recusa antes de instalar: "the current Python version (3.12.16) does not satisfy Python>=3.14"; nada instalado |

**Falta conferir (no GitHub):** o mesmo comando com a URL do GitHub e o login do Git (repositório
privado), num terminal novo com o PATH real. Fica para a validação da tag (T047).
