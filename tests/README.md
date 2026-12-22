# Robot tests

Only this robot's own logic is tested here. The engine is tested in `python_framework_core`
(state machine, dispatcher, logging, browser, database) and the queue in `python_rpa_core`.

| Command (from the project root) | What runs |
|---|---|
| `pytest` | Unit tests: no database, browser or `.env` |
| `pytest --run-browser` | + tests marked `@pytest.mark.browser` |

## Tools (`framework_core.testing`)

| Tool | Use |
|---|---|
| `make_item({...}, item_id=1, reference="R1")` | a queue item to call `process()` directly |
| `run_robot(init, process, end_process, items=[...], env={...})` | the whole run (INIT -> items -> END) against an in-memory queue; returns exit code, summary, queue and log text |
| `FakeQueue(items, max_retries=1)` | the in-memory queue, with the real queue's rules |

Replace systems with fakes in `init` (e.g. a fake page object) so tests never open real systems
or send real messages.

`benchmarks/time_items.py` measures time per item on the test queue (not a test):
`python tests/benchmarks/time_items.py 20`
