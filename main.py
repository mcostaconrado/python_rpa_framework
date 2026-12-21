"""
Performer (equivalent to Main.xaml). Run:  python main.py

The State Machine (INIT -> GET_TRANSACTION -> PROCESS -> END) lives in the framework_core library.
This robot only provides its own functions:
- init_all_applications.py  opens the systems
- process.py                handles one queue item
- end_process.py            runs once after the items (report, notification...)

Exit code: 0 = run finished normally (job "Successful"), 1 = stopped by an error (job "Faulted").
"""
import sys
from pathlib import Path

from framework_core import run_performer

from end_process import end_process
from init_all_applications import init_all_applications
from process import process

if __name__ == "__main__":
    sys.exit(run_performer(
        init_all_applications, process, end_process,
        project_root=Path(__file__).resolve().parent,
    ))
