"""
Dispatcher: reads the source data and adds the items to the queue (Add Queue Item).
Equivalent to the Dispatcher project in the ReFramework Dispatcher/Performer pattern.
The Performer (main.py) consumes the same queue (QUEUE_NAME in .env).

Run:  python dispatcher.py

For each robot, change only:
- get_source_data:   where the data comes from (Excel, database, API...).
- build_queue_item:  how each row becomes a queue item (optional: the default takes the
                     "reference" and "priority" columns and puts everything else in the payload).

Items whose Reference already exists in the queue are skipped (Orchestrator's "Enforce unique
references"): running the dispatcher twice does not duplicate items.
"""
import sys
from pathlib import Path

from framework_core import default_build_queue_item, run_dispatcher


def get_source_data(config: dict) -> list[dict]:
    """
    Reads the source data. Returns the rows (dictionaries); a generator is fine too.
    Dates, Decimal and whole numbers read from Excel are accepted as they are.

    Example with Excel (requires: pip install openpyxl):

        from openpyxl import load_workbook
        sheet = load_workbook(resolve_path(env_required("INPUT_FILE")), read_only=True).active
        header = [c.value for c in next(sheet.iter_rows(max_row=1))]
        return [dict(zip(header, values)) for values in sheet.iter_rows(min_row=2, values_only=True)]
    """
    return []


def build_queue_item(row: dict) -> tuple[dict, str, int]:
    """
    Turns one source row into (payload, reference, priority).

    - payload:   data the Performer reads from transaction_item.specific_content.
                 Use structured fields (don't turn the dictionary into text).
    - reference: unique identifier of the item (e.g. the protocol number).
    - priority:  lower number = processed first.
    Raise an exception for an invalid row: it is logged and skipped.

    Example for a messaging robot:

        payload = {"phone": row["phone"], "name": row["name"], "message": row["message"]}
        return payload, str(row["protocol"]), 1
    """
    return default_build_queue_item(row)


if __name__ == "__main__":
    sys.exit(run_dispatcher(get_source_data, build_queue_item,
                            project_root=Path(__file__).resolve().parent))
