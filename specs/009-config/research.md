# Research: Configuração permanente (`spdf config`)

**Feature**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Date**: 2026-12-01

Sondagens executadas em 2026-12-01 no `.venv` do projeto (Windows 11, Python 3.14.2).

---

## R1. Local do arquivo

**Decisão:** `%APPDATA%\spdf\config.toml`.
- Se `APPDATA` não existir, usa `~\AppData\Roaming\spdf`.
- Se nem a pasta do usuário puder ser determinada (`Path.home()` falha), a configuração fica **indisponível**: a leitura devolve os padrões com um aviso `no_location`, e `set`/`reset` levantam `ConfigFileError` (código 1).
- A variável `SPDF_CONFIG_DIR` troca a pasta, **só para testes e diagnóstico**. Ela segue o modelo do `SPDF_CACHE_DIR` da 002.
- `SPDF_CONFIG_DIR` não é uma camada de prioridade de valores: a spec exclui variáveis de ambiente como fonte de valores, e esta só muda **onde** fica o arquivo.

**Justificativa:**
- **Por que `%APPDATA%` (Roaming):** é o lugar padrão do Windows para preferências do usuário. O arquivo não contém dados pessoais, então pode acompanhar o perfil em rede.
- **Texto do OCR continua em `%LOCALAPPDATA%`:** ele contém dados pessoais e não deve ser sincronizado (Princípio II).
- **Testes isolados:** sem a variável, a suíte usaria a configuração real do desenvolvedor, e o resultado dos testes mudaria conforme a máquina (SC-004).

**Alternativas:**
- Guardar junto com o cache em `%LOCALAPPDATA%`: rejeitado, porque mistura preferências com dados pessoais e porque o usuário escolheu `%APPDATA%`.
- `~\.spdf.toml`: rejeitado, porque foge da convenção do Windows.

## R2. Ler e gravar TOML

**Decisão:**
- **Leitura:** `tomllib`, da biblioteca padrão (≥ 3.11; o projeto exige ≥ 3.12).
- **Gravação:** por um gravador próprio e mínimo (~30 linhas). Ele só precisa de tabelas de um nível (`[ocr]`) com valores texto, inteiro e booleano. Os textos são gravados como *basic strings*, escapando `\`, `"` e caracteres de controle.

**Medições:**

| Item | Resultado |
|---|---|
| `import tomllib` | 1,6 ms |
| Ler um arquivo com 6 chaves | 0,13 ms |
| Arquivo com sintaxe inválida | `TOMLDecodeError` com linha e coluna |
| Arquivo com bytes que não são UTF-8 | `UnicodeDecodeError` |
| `ocr = 5` (seção que não é tabela) | Lido sem erro: precisa de validação de estrutura (R6) |

**Justificativa:**
- **Gravador próprio:** o núcleo continua sem dependência nova. O teste `test_core_dependencies` lista as dependências permitidas, e o Princípio IV pede núcleo enxuto. O formato gravado é pequeno e fechado.
- **Ida e volta testada:** todo arquivo gravado é relido com `tomllib` nos testes.

**Alternativas:**
- `tomli-w` (MIT): resolve só a gravação, ao custo de uma dependência obrigatória a mais.
- `tomlkit` (MIT): preservaria os comentários escritos à mão, mas é maior e só valeria pelos comentários, que a spec aceita perder. Fica como evolução possível.

## R3. Gravação atômica, concorrência e cópia de segurança

**Decisão:**
- **Gravação:** num arquivo temporário na mesma pasta (`config.toml.<pid>.tmp`), seguido de `flush` + `os.fsync` e de `os.replace` para `config.toml`. Se algo falhar, o temporário é apagado e o arquivo anterior fica intacto.
- **Concorrência:** cada `set`/`reset` relê o arquivo, aplica a mudança e grava. Duas gravações simultâneas resultam na última vencendo (spec), nunca num arquivo misturado, porque o `os.replace` é atômico no mesmo volume.
- **Cópia do `reset --all` com arquivo ilegível:** `os.replace` para `config.toml.bak`; se esse nome existir, usa `config.toml.2.bak`, `config.toml.3.bak` e assim por diante. Nunca sobrescreve.
- **Limpeza das cópias (Princípio II):** um `reset --all` com o arquivo legível ou ausente apaga o arquivo **e** todas as cópias (`config.toml.bak` e `config.toml.N.bak`). Com o arquivo ilegível, ele só cria a nova cópia e avisa que o próximo `reset --all` a apagará. A listagem do `spdf config` mostra as cópias existentes, para que nenhuma fique esquecida.
  - Assim, todo arquivo que o `spdf` cria na pasta de configuração pode ser apagado por um comando do próprio programa, como pede a constituição.

**Justificativa:** é o padrão já usado no projeto para nunca deixar um arquivo pela metade, e não exige trava.

**Alternativas:** trava de arquivo, rejeitada: o arquivo é pequeno, editado raramente e "a última vence" é aceitável pela spec.

## R4. Onde a prioridade é resolvida

**Decisão:** o **`search`** resolve a prioridade (linha de comando → arquivo → padrão), em `search/config_admin.py` ([R12](#r12-reuso-por-outra-interface)). O CLI informa só o que o usuário digitou nesta execução e recebe os valores em vigor para montar o `ExtractOptions`.
- Os filtros recebem só valores prontos, como hoje.
- **`check-ocr`:** o motor padrão e o teto em vigor passam como argumentos para `ocr_status()`.
- **Origem de cada valor:** o resultado guarda de onde ele veio (`cli`, `config`, `default`), para as mensagens que citam a configuração (FR-019, FR-022d).

**Regras de uso do OCR**, que mudam a validação do CLI em relação à 002:

| `--ocr` | `--no-ocr` | `ocr.enabled` | OCR na execução | Opções `--ocr-*` / `--no-cache` informadas |
|---|---|---|---|---|
| sim | não | qualquer | ligado (origem `cli`) | aceitas |
| não | sim | qualquer | desligado | erro de uso (2) |
| sim | sim | qualquer | — | erro de uso (2) |
| não | não | `true` | ligado (origem `config`) | aceitas |
| não | não | `false`/padrão | desligado | erro de uso (2), como na 002 |

Chaves gravadas (`ocr.engine`, `ocr.dpi`...) **nunca** contam como opções informadas.

**Justificativa:**
- Mantém os filtros sem saber que a configuração existe.
- Mantém o `run_extract(options)` determinístico e fácil de testar.
- Qualquer interface (CLI ou janela) obtém a mesma decisão chamando a mesma função.

**Alternativas:** cada filtro ler a configuração, rejeitada: espalha a regra de prioridade e quebra a independência dos filtros.

## R5. Lugar na arquitetura

**Decisão:** novo pacote `spdf.config` (chaves, valores, leitura e gravação do arquivo), **abaixo do `search`**, na camada dos filtros.
- No import-linter, os níveis passam a ser `cli` > `search` > `config | filtros` > `shared`, e o `config` entra no contrato de independência: filtros não importam `config` e vice-versa.
- **Imports permitidos:** `config` importa só `shared` e a biblioteca padrão. O `search` importa o `config`. O `cli` continua conhecendo só o `search` e o `shared`, como manda a ARQUITETURA §4.
- **Validação que precisa do sistema:** a checagem de que o motor está instalado, ao gravar `ocr.engine`, fica no `search` (`config_admin.py`), que já conhece o registro de motores. Assim o `config` não depende dos filtros.

**Justificativa:**
- É uma mudança estrutural mínima e verificável por teste (Princípio VI).
- Preserva a regra "só o `cli` conhece o `search`" sem exceção.
- O `config` fica reutilizável pelo futuro `find` (007) e pela interface de janela ([R12](#r12-reuso-por-outra-interface)).

**Registro:** a decisão vai para o ADR 0012 (configuração permanente) e para a ARQUITETURA §4 e §9.

**Alternativas:**
- Pôr tudo em `shared`: rejeitado, porque o `shared` é para contratos, não para entrada e saída de arquivos.
- Pôr dentro do `cli`: rejeitado, porque o 007 e a interface de janela também vão precisar dele.
- `config` na camada do `search` (versão anterior deste plano): rejeitada, porque obrigava o CLI a orquestrar as regras do `set` e da prioridade, que a janela teria de duplicar.

## R6. Declaração das chaves e validação

**Decisão:** cada chave é um `ConfigKey` declarado numa tupla `KEYS`, em `spdf/config/keys.py` ([data-model](data-model.md)). Acrescentar uma chave = acrescentar uma entrada (FR-023, SC-005).

Os tipos são reaproveitados:

| Tipo | Na linha `set` | No arquivo | Exibição |
|---|---|---|---|
| `choice` | um dos valores listados | texto | o valor |
| `int_range` | inteiro dentro da faixa | inteiro | o número |
| `bool` | `sim`/`não`, `true`/`false`, `on`/`off`, `1`/`0` (sem diferenciar maiúsculas; `nao` sem acento aceito) | booleano TOML | `sim`/`não` |
| `size` | número com `MB` ou `GB`, ponto ou vírgula decimal, espaço opcional (`500MB`, `1,5 GB`) | texto normalizado (`"500MB"`, `"1.5GB"`) | como no `check-ocr` (`500,0 MB`, `1,5 GB`) |
| `engine_name` | nome no formato de entry point (`[a-z0-9_-]+`) **e** instalado (checado pelo CLI, R7) | texto | o nome |

**Unidades:** `MB` = 1.024² bytes e `GB` = 1.024³ bytes, iguais às do `format_bytes` e ao teto atual (`1 << 30`), para que "1 GB" signifique o mesmo em todos os lugares. A faixa vai de 100 MB a 100 GB.

**Estrutura do arquivo, validada após o `tomllib`:**
- **Raiz:** só tabelas (seções).
- **Chaves:** dentro de uma seção conhecida, só valores simples.
- **Seção desconhecida ou chave desconhecida:** aviso e ignorar (FR-014).
- **Seção conhecida que não é tabela** (`ocr = 5`): aviso de "valor inválido" e as chaves da seção ficam no padrão.
- **Tipo errado** (`dpi = "alto"`): valor inválido, que fica no padrão com aviso.

**Sugestão de chave parecida:** `difflib.get_close_matches` (biblioteca padrão). Na sondagem, `ocr.engin` → `ocr.engine`.

**Alternativas:** um esquema genérico (pydantic, JSON Schema), rejeitado: é uma dependência e uma cerimônia desproporcionais para 6 chaves (Princípio VII).

## R7. `ocr.engine`: motor não instalado

**Problema encontrado na spec:** dois trechos pediam comportamentos opostos para o mesmo estado observável, um motor gravado que não está entre os instalados.
- **US5, cenário 3:** "motor inexistente escrito à mão" → usar o padrão, com aviso.
- **US1, cenário 6, e FR-019:** motor desinstalado depois → recusar a execução, sem troca automática.

**Decisão:** vale o **FR-019**. Ao ler o arquivo, `ocr.engine` só é validado **na forma** (nome bem formado). Se o nome está bem formado mas o motor não está instalado, a execução com OCR é recusada com a mensagem da 002, acrescida de "escolhido na configuração (`ocr.engine`); para mudar: `spdf config set ocr.engine <nome>` ou `spdf config reset ocr.engine`".
- O exemplo da US5, cenário 3, passa a ser `ocr.dpi = 5000`.
- O `set` continua exigindo um motor instalado (edge case da spec).

**Justificativa:**
- A 002 decidiu que **não há troca automática de motor**. Cair em silêncio no `windows` faria o usuário achar que usou um motor e ter usado outro (Princípio III).
- Um nome mal formado (ex.: `"rapid ocr!"`) não pode ser um motor; esse caso vai para o padrão com aviso, como os outros valores inválidos.

**Alternativas:** validar a instalação na leitura e cair no padrão, rejeitada pelo motivo acima.

## R8. Avisos e mensagens

**Decisão:**
- **Quem lê a configuração:** `extract`, `check-ocr` e `config`. O `clear-cache` não usa nenhuma chave e não a lê, então nunca mostra aviso de configuração.
  - A spec dizia "todo subcomando" (FR-013 e US5, cenário 1). A redação passa a ser "todo subcomando que usa a configuração", que é a intenção (o aviso existe porque o resultado muda).
- **Saída dos avisos:** vão para o **stderr**, com o prefixo `⚠ Configuração:`, antes de qualquer outra saída, também com `--quiet`. No `extract` com `--log`, entram no log como `config-warning ...` (FR-016).
- **Avisos dentro do `spdf config`:** a listagem os mostra no final (FR-006) e não os repete no começo.
- **Linha do resumo quando o OCR veio da configuração** (FR-022d), mostrada também com `--quiet`:
  `ℹ OCR ligado pela configuração (ocr.enabled). Para desligar nesta busca: --no-ocr`

**Justificativa:** o stderr não mistura os avisos com a saída que scripts leem, como o `config get`.

## R9. Teto do cache configurável

**Decisão:**
- **Teto em vigor na busca:** vai no `ExtractOptions.ocr_cache_limit` (bytes); o `_enforce_cache_limit` o repassa ao `OcrCache.enforce_limit(limit)`, que já recebe o teto como parâmetro.
- **`check-ocr`:** o `OcrCache.stats(limit)` passa a receber o teto em vigor.
- **Aviso ao reduzir o teto:** no `update_setting("ocr.cache_max", ...)`, o `search` consulta o uso atual do cache. Se o uso passar do novo teto, avisa que o excesso será descartado na próxima busca com OCR, ou na hora com `spdf clear-cache`.
- **O `set` não apaga nada do cache:** a configuração só guarda a preferência.

**Justificativa:** a regra de descarte da 002 fica igual; só o número muda.

## R10. Estratégia de testes

**Decisão:**
- **Isolamento:** uma fixture `autouse` em `tests/conftest.py` aponta `SPDF_CONFIG_DIR` para uma pasta temporária vazia. Toda a suíte da 0.3.0 roda "sem configuração" (SC-004).
- **Unidade (`tests/unit/config/`):**
  - conversão e validação de cada tipo;
  - ida e volta do gravador TOML;
  - leitura com arquivo ausente, vazio, ilegível, não UTF-8, com chave ou seção desconhecida, com tipo errado e com seção que não é tabela (SC-002);
  - prioridade em todas as combinações (SC-003, parametrizado);
  - gravação atômica com `os.replace` falhando por monkeypatch (SC-008);
  - nomes da cópia de segurança e limpeza das cópias pelo `reset --all`;
  - pasta de configuração indisponível (`Path.home()` falhando por monkeypatch).
- **Chave fictícia (SC-005):** declarada por monkeypatch na tupla `KEYS`. O teste verifica listagem, `get`, `set`, `reset`, recusa de valor inválido e prioridade.
- **Integração (`tests/integration/test_config_cli.py`, `test_extract_config.py`):**
  - `spdf config` de ponta a ponta;
  - `extract` com `ocr.enabled`, `ocr.rotate` e `ocr.engine` gravados, usando o motor falso da 002 (`tests/fake_ocr.py`);
  - `--no-ocr` e o conflito `--ocr --no-ocr`;
  - `check-ocr` com motor e teto da configuração.
- **Arquitetura:** o contrato de camadas do import-linter ganha o `config`. A fixture de integridade da entrada continua em todos os testes com pasta de entrada (SC-007).
- **Desempenho (SC-006):** um teste unitário mede `load()` de um arquivo típico (folga ampla: < 50 ms).

## R11. Desempenho

**Medições:**
- ler a configuração: ~2 ms (import do `tomllib` + leitura);
- descobrir os motores para validar o `ocr.engine` no `set`: 4 ms;
- importar o `spdf.cli.app` hoje: ~290 ms.

**Conclusão:** a configuração acrescenta menos de 1% ao início de qualquer subcomando. A SC-006 (< 50 ms) é atendida com folga, sem cache nem leitura preguiçosa.

## R12. Reuso por outra interface

**Contexto:** o usuário planeja uma interface de janela para o `spdf`, na mesma máquina e convivendo com a linha de comando (não a substitui; não é web nem acesso pela rede).

**Decisão:**
- **As regras de configuração ficam no `search`**, em `search/config_admin.py`, com funções que não imprimem nem encerram o programa:
  - `list_settings()`: chaves com valor, origem e descrição, mais os avisos de leitura;
  - `update_setting(key, raw)`, `reset_setting(key)` e `reset_all()`: devolvem um resultado (valor gravado e avisos) ou levantam `ConfigUsageError` (código 2 no CLI) ou `ConfigFileError` (código 1 no CLI), com a mensagem pronta;
  - `effective_extract_settings(request)`: recebe o que foi pedido nesta execução (`--ocr`, `--no-ocr`, `--ocr-*`) e devolve os valores em vigor com a origem de cada um, ou um erro de uso. Contém a tabela da R4.
- **O CLI vira só apresentação:** traduz argumentos, imprime e escolhe o código de saída. Uma janela faria o mesmo com caixas de diálogo.
- **O formato continua TOML:** a janela não lê o arquivo diretamente, só pelas funções acima. Para duas interfaces abertas ao mesmo tempo, valem a gravação atômica e o "reler antes de gravar" (R3).
- **Dados de uma futura janela:** o estado com dados pessoais (histórico de termos, resultados recentes) não vai para o `config.toml`, porque `%APPDATA%` pode ser sincronizado. Fica no `%LOCALAPPDATA%`. Isso está fora desta etapa.

**Justificativa:**
- É o padrão já usado pelo `ocr_admin.py` da 002 (`validate_ocr`, `ocr_status`).
- As regras passam a ser testadas chamando funções, sem simular o terminal.
- Mover depois custaria reescrever código já testado.

**Alternativas:** deixar as regras no CLI e extraí-las quando a janela existir, rejeitada pelo custo de mover código testado e pelo risco de duas cópias divergentes.
