<!-- harness-generated: 0.3.0 sha=84b53e0a43c75f2d -->
# wifi-task-icon

python. Instalado por harness:install 0.3.0 — teto de autonomia:
`autonomo`, dono: Flavio Magacho (`.harness/harness.json`).

## Comandos
- `PYTHONPATH=src python3 -m pytest -q` — testes (só `rede`, sem GTK)
- `ruff check .` e `ruff format .` — lint (está no gate de turno) e formato
- `./install.sh` — instala para o usuário e reinicia o ícone. Dependências GTK
  vêm do `apt` (ver README), não do PyPI
- `./.harness/gate-size.sh` — tamanho: arquivo acima de 400 linhas não cresce
- `./.harness/gate-size.sh --tighten` — baixa o baseline dos que encolheram
- `./.harness/stats.sh` — o que o harness barrou, reprovou e congelou

## Módulos

- `src/wifi_task_icon`

Cada um tem seu `CLAUDE.md`. Leia o do módulo antes de editar dentro dele.

## Nunca
- Escrever em produção. Prod é read-only para você: investigar sim, alterar não
- Commitar `.env*` ou qualquer credencial
- Editar migration já aplicada — criar nova
- Fazer crescer arquivo que já está acima do teto de tamanho. Se a
  mudança cabe lá, ela cabe num arquivo novo com responsabilidade própria
- Partir arquivo em `-parte2` para passar no gate: satisfaz o número e
  piora o código. Parta por responsabilidade ou não parta

## Antes de começar
Quando a tarefa for irreversível ou de blast radius largo — migration,
mudança de contrato, dado em produção — pergunte antes de escrever.
Perguntas em lote, com um default proposto para cada uma. Entregue as
premissas assumidas e o critério de aceitação por escrito. Tarefa
pequena e reversível não merece pergunta alguma.

## Ao terminar uma tarefa
Um hook roda os gates sobre os arquivos desta sessão. Se reportar erro,
corrija antes de dizer que terminou — não é opcional, e não é sobre
trabalho de outra pessoa.
