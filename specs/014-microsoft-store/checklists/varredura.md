# Varredura do histórico antes de abrir o repositório (T063)

[R15](../research.md#r15-varredura-antes-de-abrir-o-repositório) · FR-028 · feita em 2026-12-22, no
commit `590ee53` da branch `feat/014-microsoft-store`.

**Resultado: nenhum achado real.** Nada impede tornar o repositório público. Este arquivo tem só o
resumo: os valores conferidos ficaram fora dele de propósito.

## O que foi lido

| Parte | Quantidade |
|---|---|
| Commits de todas as branches (locais e as remotas já baixadas) e tags | 210 |
| Commits que só existem no reflog (de amends e rebases) | 17 |
| Commits soltos, fora de qualquer referência, mais 1 arquivo solto | 27 |
| Textos lidos: cada versão de cada arquivo, mensagens de commit e de tag | 1.926 |
| Caminhos de arquivo que já existiram no histórico | 764 |

Os commits soltos entram porque o que foi enviado ao GitHub e depois substituído continua guardado
lá e pode aparecer num pull request.

## Conferências

| # | Procura | Como | Resultado |
|---|---|---|---|
| 1 | Senhas, chaves e tokens | gitleaks 8.30.1 (MIT), SHA-256 conferido com a lista da release, em todo o histórico, no reflog e no conteúdo dos commits soltos | Nenhum. Os 213 avisos na pasta do projeto estão em bibliotecas de terceiros dentro de `.venv\` e `build\`, que o git ignora |
| 2 | Documentos reais | Tipos de arquivo de todo o histórico | Nenhum PDF, planilha, CSV, banco de dados, Word ou captura de tela. Só código, textos, os ícones do app e os resultados esperados dos testes de ouro |
| 3 | Metadados escondidos nas imagens | Blocos de texto dos 37 PNG e ICO do histórico | Nenhum (nem autor nem caminho de pasta) |
| 4 | Arquivos apagados | Caminhos que existiram e não existem mais | Um teste antigo, sem dado pessoal |
| 5 | CPF, CNPJ, RG e telefone | Formatos com e sem pontuação, com conferência dos dígitos verificadores | Só exemplos de documentação (sequências como 123.456.789-09 e zeros) e um trecho de hash no `uv.lock` |
| 6 | E-mails | Todos os endereços no conteúdo e nas mensagens | Só o contato público do app e o endereço sem resposta da ferramenta de IA nos commits. O e-mail do autor só aparece como autor dos commits, aceito no R15 |
| 7 | Pastas de pessoas e da máquina | Caminhos de usuário do Windows, outros discos e rede; o nome da pasta do usuário e o caminho do projeto | Só exemplos (`D:\RH\...`, `\\server\share`, usuários de exemplo). A pasta real do usuário e o caminho do projeto não aparecem em nenhuma versão |
| 8 | Nomes de pessoas | 826 nomes próprios compostos extraídos e revistos um a um | Nomes de exemplo comuns e variações com erro proposital, nomes de autores de bibliotecas nas licenças e o nome do autor. Empresa e condomínio só de exemplo |
| 9 | Local de trabalho | Menções a colegas, escritório, empresa | Só de forma genérica: a origem do projeto (para colegas de escritório). Nenhum nome, cargo ou empresa |
| 10 | Configurações locais | Arquivos de ferramentas no histórico | Só os modelos do Spec Kit e as skills dele. As permissões locais do Claude Code nunca entraram |

## O que esta varredura não alcança

O acesso ao GitHub não estava disponível na máquina da varredura. Antes de tornar o repositório
público (T066), o autor confere no próprio GitHub, que também fica visível:

- **Pull requests**, abertos e fechados, com os comentários;
- **Issues, Discussions e Wiki**, se existirem;
- **Releases** e os arquivos anexados a elas;
- **Actions**: os registros das execuções, se houver;
- **Branches que só existem no GitHub**: as que a máquina não baixou.

## Ponto para o autor decidir

- **Nome no `LICENSE`:** está com o nome completo do autor, em parte com minúsculas, e a Store mostra
  só "Luan Velloza". Não é vazamento, é o nome do autor. Só fica estranho com o repositório aberto.

## Proteção daqui para frente

- O `.gitignore` passou a recusar PDF, planilhas, CSV, bancos de dados e `.env`. Um arquivo desses
  que precise mesmo entrar vai com `git add -f`, de propósito.
- `tests/architecture/test_public_repository.py` falha se um desses tipos de arquivo estiver no
  repositório.

## Como repetir

Antes de cada versão, ou se aparecer dúvida:

```powershell
gitleaks git --log-opts="--all --reflog" --redact .
gitleaks dir --redact .        # avisos em .venv\ e build\ são de bibliotecas de terceiros
```

A busca de dados pessoais (itens 5 a 9) é feita sobre `git rev-list --all --reflog --objects`, e
cada achado é conferido à mão.
