# Contrato: linha de comando (014)

Só o que muda. O resto do [docs/CLI.md](../../../docs/CLI.md) continua valendo, inclusive os códigos
de saída.

## 1. Versão

`spdf --version` no app da Store: `spdf 1.0.0 (Microsoft Store)`.

## 2. A pergunta

**Quando:** `extract`, `extract --from-csv`, `find` e `ocr fill`, com o OCR ligado (na linha ou na
configuração), `ocr.keep_text = ask`, depois de validar as opções e antes de ler qualquer PDF. O
`ocr fill --dry-run` também pergunta, porque o texto da amostra de tempo fica guardado (revisto na
implementação: antes, ele não perguntava).

**Com terminal** (entrada e saída de erro), na saída de erro, também com `-q`:

```text
O texto lido das páginas escaneadas pode ficar guardado neste computador,
criptografado, para as próximas buscas serem mais rápidas.
O SearchPDF não envia seus documentos a ninguém.
Guardar? [s/n]:
```

- `s`/`sim` e `n`/`não`/`nao`, sem diferenciar maiúsculas; outra resposta ou Enter pergunta de novo;
- a resposta grava `ocr.keep_text` e mostra `Para mudar depois: spdf config set ocr.keep_text yes|no`;
- Ctrl+C sai com o código de hoje para interrupção, sem gravar a escolha nem criar a pasta de saída.

**Sem terminal:** não espera, não guarda e não grava a escolha. Um aviso na saída de erro (não com
`-q`):

```text
ℹ O texto lido não será guardado: ainda não foi escolhido se ele pode ficar neste computador.
  Para escolher: spdf config set ocr.keep_text yes (ou no)
```

O resultado e o código de saída são os mesmos de uma busca que guarda.

## 3. `ocr.keep_text`

- Aparece no `spdf config` com a descrição "Guardar o texto lido pelo OCR: ask (perguntar), yes ou no".
- `spdf config set ocr.keep_text no` com texto guardado acrescenta:
  `Há N páginas guardadas. Para apagar: spdf ocr clear`.

## 4. `spdf ocr fill` sem poder guardar

Com `no`, ou com `ask` sem terminal, sai com o código 2 antes de ler, também com `--dry-run`:

```text
✖ Preparar uma pasta serve para guardar o texto lido, e a opção atual é não guardar.
  Para guardar: spdf config set ocr.keep_text yes
```

## 5. Dados antigos

Na primeira execução da versão nova (fora `--version` e `--help`), se havia texto guardado, uma vez só,
na saída de erro, também com `-q`, porque dados foram apagados:

```text
ℹ O texto guardado pela versão anterior (N páginas) não era criptografado e foi apagado.
  As páginas escaneadas serão lidas de novo quando forem necessárias.
```

Se estiver em uso e não puder ser apagado, nada aparece, e a limpeza se repete na próxima vez. O `spdf gui` não mostra o aviso: quem mostra é a janela.

O histórico antigo da janela também é convertido pelo terminal, sem aviso, porque nada se perde.

## 6. Outros motores

"Outros motores de OCR (ex.: rapidocr) não vêm nesta instalação: veja "Motores de OCR" no guia de
instalação (INSTALACAO.md)." O mesmo texto no executável e no app da Store.

## 7. `spdf ocr`

"Contém texto de documentos (dados pessoais)" vira "Criptografado: só a sua conta do Windows consegue
ler". Com `no`, mostra também `Guardar: não`.
