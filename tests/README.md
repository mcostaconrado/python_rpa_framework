# Testes do Python ReFramework

## Instalação

```
pip install -r requirements-dev.txt
```

## Como rodar

| Comando (na raiz do projeto) | O que roda | Precisa de |
|---|---|---|
| `pytest` | Testes unitários | Nada além do Python e dos pacotes |
| `pytest --run-browser` | + testes com o Edge (headless) | Microsoft Edge |
| `pytest --run-db` | + testes com o banco | `.env` com `SQL_*` e `TEST_QUEUE_NAME` |
| `pytest --run-browser --run-db` | Tudo | Os dois acima |

Os testes que não podem rodar aparecem como `skipped`, com o motivo.

## Testes com banco (`--run-db`)

- Precisam de uma fila de teste em `dbo.QueueDefinitions` e da variável
  `TEST_QUEUE_NAME` no `.env` (ou no ambiente). **O nome precisa começar com `TEST_`**:
  os testes se recusam a rodar em qualquer outra fila.
- Cada teste cria itens com Reference `PYTEST-xxxx` e **apaga esses itens ao final**,
  mesmo se falhar.
- As linhas de log em `dbo.RobotLogs` (processo `Robo_Teste`) ficam, como em uma
  execução real.
- A fila de teste não pode ter itens `NEW` de outras pessoas durante a execução
  (o robô pegaria o item errado). Não rode os testes de banco ao mesmo tempo que
  outra pessoa na mesma fila de teste.

## O que cada arquivo cobre

| Arquivo | Cobre |
|---|---|
| `test_state_machine.py` | Fluxo do `main.py`: resultados por item, status registrado uma vez, limpeza sempre executada, fallback de kill, exit codes, Ctrl+C |
| `test_set_transaction_status.py` | Novas tentativas ao registrar o status e argumentos enviados à fila |
| `test_settings.py` | Configurações do `.env`: obrigatórias, inválidas, mínimos; conexão sem credenciais no código |
| `test_logging.py` | Arquivo de log, ID do item em cada linha, stack trace, screenshots, retenção, aviso do driver antigo |
| `test_sql_log_handler.py` | Logs no banco: lotes, queda e retorno do banco, ordem, limite de memória, encerramento rápido |
| `test_queue_connection.py` | Reuso da conexão, renovação por ociosidade, reconexão após erro, datas do driver antigo |
| `test_dispatcher.py` | `dispatcher.py`: payload, linhas inválidas, References repetidas, exit code |
| `test_browser.py` | Edge real: dois sistemas, close, kill, INIT que falha no meio, screenshots reais |
| `test_queue_db.py` | SQL da fila no banco real: status idempotente, retry, Reference única (inclusive concorrente), datas, reconexão |
| `test_end_to_end_db.py` | Fluxo completo: dispatcher -> main.py -> logs em `dbo.RobotLogs` |

`benchmarks/time_items.py` mede o tempo por item (não é um teste):
`python tests/benchmarks/time_items.py 20`
