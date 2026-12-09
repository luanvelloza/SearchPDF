# ADR 0017 — Dependências travadas: registro com hashes, faixas testadas e quarentena

- **Status:** Aceito
- **Data:** 2026-12-08

## Contexto

Até a 0.8.0, as dependências eram declaradas só com mínimos (`typer>=0.29`) e instaladas com o
`pip`. Isso deixava três riscos abertos:
- **Quebra silenciosa:** uma versão nova de uma biblioteca, mesmo indireta, entrava na próxima
  instalação sem teste. O `spdf` usa partes internas do Typer, que é da série 0.x.
- **Ambientes diferentes:** a máquina do mantenedor, uma máquina nova e o executável (005)
  podiam ter versões diferentes de tudo.
- **Pacote malicioso:** um nome parecido, uma versão adulterada publicada no PyPI ou um arquivo
  trocado no caminho seriam instalados sem conferência.

A etapa 005 passa a distribuir o `spdf` (instalação pelo Python e executável), o que torna esses
riscos dos usuários, não só do mantenedor. A constituição 2.3.0 trocou a regra "dependências
instaladas via `pip`" pelo registro de versões.

## Decisão

- **Registro de versões: `uv.lock`**, gerado e lido pelo [uv](https://docs.astral.sh/uv/)
  (Astral, MIT/Apache-2.0), na raiz e versionado. Ele tem a versão exata e o hash SHA-256 de cada
  arquivo de todas as bibliotecas, diretas e indiretas, de todos os extras e grupos, num único
  arquivo para todas as plataformas.
  - O ambiente de desenvolvimento é criado só por `uv sync --locked --all-extras`, que recusa um
    registro desatualizado e um arquivo com hash diferente.
  - Os testes e a geração do executável usam o mesmo registro.
  - As ferramentas viram grupos (PEP 735): `dev` (testes), `build` (empacotador) e `audit`
    (pip-audit). `spdf[dev]` deixou de existir para quem instala o programa.
- **Faixas testadas no `pyproject.toml`:** cada dependência direta tem um mínimo (a versão do
  registro na entrega) e um teto (a próxima versão que pode quebrar; a próxima menor na série
  0.x). Quem instala pelo Python não lê o `uv.lock`; para ele, o teto é a proteção. O
  `requires-python` é `>=3.14`, sem teto. Um teste de arquitetura confere as faixas.
- **Atualização deliberada com quarentena de 7 dias:** `[tool.uv] exclude-newer` guarda uma
  **data absoluta**, e `scripts/update_deps.py` a move para hoje − 7 dias antes de
  `uv lock --upgrade`. Uma correção de segurança passa antes por `exclude-newer-package`, só para
  aquele pacote, com justificativa.
- **Vulnerabilidades:** `scripts/audit_deps.py` exporta o registro com hashes e roda o
  **pip-audit** (PyPA, Apache-2.0) contra a base pública. Exceções ficam em
  `packaging/audit-exceptions.toml`, com justificativa e data de revisão; vencida, a exceção
  volta a bloquear.
- **Licenças:** `scripts/licenses.py` (só biblioteca padrão) gera `THIRD_PARTY_LICENSES.md` e a
  lista do pacote, copia os textos e falha com licença proibida ou desconhecida. Confere à parte
  as ferramentas (`--tools`), pela regra da constituição 2.3.0 para elas.
- **Dependência nova:** só depois de conferidos nome exato, autor, origem, licença e
  necessidade, registrados no plano da funcionalidade (`CONTRIBUTING.md`).

## Consequências

**Positivas:**
- O mesmo commit dá as mesmas versões em qualquer máquina e no executável.
- Um arquivo adulterado é recusado pelo hash; uma versão nova só entra quando o mantenedor
  atualiza, depois da quarentena e dos testes.
- O uv instala o Python 3.14 sozinho, numa máquina nova e na instalação pelo Python.

**Negativas / riscos:**
- Mais uma ferramenta (o uv) para o mantenedor e para quem instala pelo Python.
- As atualizações não chegam sozinhas: dependem do roteiro de versão e dos alertas
  (Dependabot alerts no GitHub e `audit_deps.py`).
- O teto exige subir a faixa à mão quando sai uma série nova. O `update_deps.py` avisa quais
  dependências têm versão fora da faixa.
- Os pacotes `winrt` têm versões com época (`4!10.0.x`, o pywinrt 4); o teto delas é a época
  seguinte (`<5!0`).

## Alternativas consideradas

- **pip-tools (`pip-compile --generate-hashes`):** mantém só o pip, mas gera um arquivo por
  plataforma e por combinação de extras, não tem quarentena nem instala o Python, e quem instala
  ainda precisaria de outra ferramenta.
- **`pylock.toml` (PEP 751):** é o formato padrão, mas o suporte do pip ainda é experimental. O uv
  exporta esse formato se um dia for preciso.
- **Versões exatas (`==`) no `pyproject.toml`:** impedem correções de segurança dentro da série e
  duplicam o registro.
- **Quarentena por duração relativa (`"7 days"`):** muda de resultado a cada dia e não é
  reproduzível.
- **`pip-licenses` e `safety`:** mais uma dependência (e, no `safety`, uma base comercial) para
  o que a biblioteca padrão e a ferramenta da PyPA resolvem.
