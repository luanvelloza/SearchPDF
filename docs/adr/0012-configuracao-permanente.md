# ADR 0012 — Configuração permanente em TOML, com as regras no `search`

- **Status:** Aceito
- **Data:** 2026-12-01

> **Atualização (0.8.0):** `check-ocr` e `clear-cache` viraram `spdf ocr` e `spdf ocr clear`, sem apelidos. Ver [ADR 0014](0014-comando-ocr.md).

## Contexto

A etapa 009 permite guardar preferências que hoje precisam ser digitadas em toda busca: o motor de OCR, deixar o OCR sempre ligado, a orientação fixa e o teto do cache. Três fatos pesaram na decisão:
- **Duas classes de dado:** o projeto já guarda dados pessoais (o texto do OCR, em `%LOCALAPPDATA%`). Preferências não contêm dados pessoais e podem acompanhar o perfil do usuário.
- **Mais de uma interface:** o usuário planeja uma interface de janela na mesma máquina, convivendo com a linha de comando.
- **Núcleo enxuto:** a constituição (Princípio IV) pede um núcleo sem dependências desnecessárias.

## Decisão

- **Arquivo:** um arquivo TOML em `%APPDATA%\spdf\config.toml`. Ele guarda só as chaves alteradas e é gravado de forma atômica (temporário + `os.replace`). Não guarda termos, caminhos de entrada nem resultados. `SPDF_CONFIG_DIR` troca a pasta, só para testes.
- **Prioridade:** linha de comando → `config.toml` → padrão do programa.
- **Leitura tolerante:** arquivo ilegível, chave desconhecida ou valor inválido geram aviso, e o programa segue com os padrões. Um motor gravado que não está instalado **recusa** a busca com OCR, em vez de trocar de motor em silêncio (decisão da 002).
- **Leitura e gravação:** a leitura usa o `tomllib`, da biblioteca padrão. A gravação usa um gravador próprio mínimo, porque o formato é fechado (tabelas de um nível, com textos, inteiros e booleanos), sem dependência nova.
- **Arquitetura:**
  - o pacote **`spdf.config`** (chaves, valores, arquivo, prioridade) fica abaixo do `search`, no contrato de independência junto com os filtros, e importa só o `shared`;
  - as **regras** que combinam a configuração com o resto do programa ficam no `search`, em `search/config_admin.py`: a decisão de OCR ligado, a validação contra os motores instalados e o aviso do teto do cache. Essas funções devolvem resultados e avisos e nunca imprimem nem encerram o programa;
  - o `cli` só traduz argumentos, imprime e escolhe o código de saída. A futura janela fará o mesmo com as mesmas funções.
- **Chaves declarativas:** cada chave é uma entrada na tupla `KEYS`. Uma etapa nova acrescenta a sua sem mudar o mecanismo.
- **Cópias de segurança:** um `reset --all` com o arquivo ilegível o guarda como `config.toml[.N].bak`; o `reset --all` seguinte apaga as cópias. Todo arquivo auxiliar pode ser apagado por um comando (Princípio II).

## Consequências

**Positivas:**
- O arquivo é legível e editável à mão, e um erro nele nunca impede uma busca.
- Preferências (`%APPDATA%`) e dados pessoais (`%LOCALAPPDATA%`) ficam separados, e o `clear-cache` nunca apaga preferências.
- A linha de comando e uma futura janela compartilham as mesmas regras, testadas sem simular o terminal.
- A 003 (`fuzzy.threshold`) e as etapas seguintes acrescentam chaves com uma declaração.

**Negativas / riscos:**
- Comentários escritos à mão no arquivo se perdem no próximo `set` ou `reset`, porque o `spdf` reescreve o arquivo inteiro.
- `ocr.enabled` faz toda busca usar OCR. A linha "OCR ligado pela configuração" no resumo, também com `--quiet`, e a opção `--no-ocr` mitigam a surpresa.

## Alternativas consideradas

- **SQLite junto com o cache:** rejeitado. O arquivo não seria editável à mão, o `clear-cache` (LGPD) apagaria as preferências, e um banco aberto combina mal com perfil móvel sincronizado.
- **`tomlkit` ou `tomli-w`:** rejeitados. Seriam uma dependência obrigatória nova só para gravar, ou para preservar comentários.
- **Regras dentro do `cli`:** rejeitado. A janela teria de duplicá-las.
- **Variáveis de ambiente como camada de valores:** fora do escopo; não há pedido.
