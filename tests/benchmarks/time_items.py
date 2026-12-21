"""
Mede o tempo do main.py processando N itens na fila de teste (não é um teste pass/fail).

    python tests/benchmarks/time_items.py 20

Usa TEST_QUEUE_NAME (precisa começar com "TEST_"). Os logs não vão para o banco,
para medir só o custo da fila. Os itens criados são apagados ao final.
"""
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    from dotenv import load_dotenv
    import pyodbc
    from rpa_core import Queue

    load_dotenv(PROJECT_ROOT / ".env")
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    queue_name = os.getenv("TEST_QUEUE_NAME", "").strip()
    if not queue_name.startswith("TEST_"):
        print("Defina TEST_QUEUE_NAME começando com 'TEST_' (no .env ou no ambiente).")
        return 1

    prefix = f"BENCH-{uuid.uuid4().hex[:6]}"
    with Queue(queue_name=queue_name, worker_id="benchmark") as queue:
        for i in range(count):
            queue.add_item({"n": i}, reference=f"{prefix}-{i:04d}")
        try:
            env = dict(os.environ, QUEUE_NAME=queue_name, LOG_TO_DATABASE="false")
            run = subprocess.run([sys.executable, "main.py"], cwd=PROJECT_ROOT, env=env, capture_output=True,
                                 text=True, encoding="utf-8", errors="replace")
            stamps = re.findall(r"^(\S+ \S+) .*\[STATE\] (?:GET TRANSACTION DATA|END PROCESS)", run.stdout, re.M)
            seconds = (time.mktime(time.strptime(stamps[-1], "%Y-%m-%d %H:%M:%S"))
                       - time.mktime(time.strptime(stamps[0], "%Y-%m-%d %H:%M:%S")))
            done = run.stdout.count("-> SUCCESS")
            print(f"exit code={run.returncode} | itens SUCCESS={done}/{count} | "
                  f"tempo da fila={seconds:.0f}s | por item ~{seconds / max(done, 1):.2f}s")
        finally:
            with pyodbc.connect(queue.conn_str) as conn:
                conn.cursor().execute("DELETE FROM dbo.QueueItems WHERE QueueId = ? AND Reference LIKE ?",
                                      (queue.queue_id, f"{prefix}%"))
                conn.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
