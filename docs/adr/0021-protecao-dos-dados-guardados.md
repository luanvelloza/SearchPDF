# ADR 0021 — Dados pessoais guardados com a criptografia do Windows, por escolha da pessoa

- **Status:** Aceito
- **Data:** 2026-12-20
- **Substitui parcialmente:** [ADR 0011](0011-ocr-plugins-windows-padrao.md), na parte do cache sem cifragem

## Contexto

O programa guarda dois tipos de dado pessoal no perfil: o texto lido das páginas escaneadas, junto com
o caminho de cada PDF, e o histórico da janela (pastas e termos). Até a 0.11.0, os dois ficavam
legíveis. Com a publicação para qualquer pessoa (014), isso deixa de servir: a Microsoft Store exige
proteger dados pessoais guardados e pedir permissão quando eles podem ser de saúde ou financeiros, e o
programa não sabe o que há em cada PDF.

## Decisão

- **Criptografia do Windows (DPAPI)**, no escopo da conta da pessoa, por `ctypes`
  (`spdf.shared.protection`), em todas as formas de instalação. Sem senha nova e sem dependência nova.
- **Texto do OCR:** banco novo, `ocr-texto.sqlite3`.
  - o texto de cada página é protegido pela DPAPI;
  - o caminho do PDF vira um código (`HMAC-SHA256`) com um segredo aleatório do próprio banco,
    também protegido pela DPAPI;
  - o tamanho e a data do PDF viram outro código, porque juntos identificariam um arquivo conhecido.
- **Histórico:** `historico.dat`, protegido num bloco só.
- **Sem proteção, não grava:** se o Windows não conseguir proteger, nada é guardado. O que não abrir
  conta como inexistente, e a busca lê de novo.
- **Dados antigos:** o `ocr-cache.sqlite3` é apagado na primeira execução da versão nova, com um aviso
  único. O histórico antigo é convertido e apagado.
- **Escolha:** guardar o texto lido depende de `ocr.keep_text` (`ask`, `yes`, `no`), perguntado uma vez
  antes da primeira leitura. Sem ninguém para responder (script), não guarda.
- **Ficam legíveis:** preferências, que não têm dado pessoal, e registros, que existem para a pessoa ler.

## Alternativas consideradas

| Opção | Por que não |
|---|---|
| SQLCipher | Dependência nativa nova, e a chave ainda precisaria da DPAPI |
| Biblioteca `cryptography` | Dependência grande para algo que o Windows já oferece |
| Senha da pessoa | Atrito em toda abertura; esquecer a senha perderia tudo |
| Confiar no BitLocker ou no EFS | Não dependem do programa nem existem em todas as edições |
| Hash simples do caminho | Permitiria descobrir se um PDF está lá testando nomes |
| Converter o texto antigo em vez de apagar | Guardaria dados que a pessoa nunca escolheu guardar |
| Manter o nome do banco | Uma versão antiga no mesmo computador apagaria o banco novo e o recriaria legível |

## Consequências

**Positivas:**
- Copiar os arquivos para outra conta ou outro computador não revela o conteúdo.
- A pessoa decide se a cópia do texto deve existir.

**Negativas / riscos:**
- Reler texto guardado fica mais lento: num protótipo, cerca de 1,2 s a mais em 10 mil páginas.
- Uma senha do Windows redefinida por um administrador pode tornar os dados inacessíveis; eles são
  recriados.
- A proteção não cobre um programa malicioso rodando na mesma conta nem um computador desbloqueado.
- O número de páginas, o tamanho de cada texto e o motor usado continuam visíveis no banco.
