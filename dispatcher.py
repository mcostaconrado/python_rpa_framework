"""
Dispatcher: reads the source data and adds the items to the queue (Add Queue Item).
Equivalent to the Dispatcher project in the ReFramework Dispatcher/Performer pattern.
The Performer (main.py) consumes the same queue (QUEUE_NAME in .env).

Run:  python dispatcher.py

For each robot, change only:
- get_source_data:   where the data comes from (Excel, database, API...).
- build_queue_item:  how each row becomes a queue item.

Items whose Reference already exists in the queue are skipped (equivalent to
Orchestrator's "Enforce unique references"): running the dispatcher twice
does not duplicate items.
"""
import logging
import sys

from framework.init_all_settings import init_all_settings
from framework.logger import set_queue, setup_logging, shutdown_logging
from rpa_core import Queue

log = logging.getLogger("dispatcher")


def get_source_data(config: dict) -> list[dict]:
    """
    Reads the source data. Returns a list of rows (dictionaries).

    Example with Excel (requires: pip install openpyxl):

        from openpyxl import load_workbook
        sheet = load_workbook(config["input_file"], read_only=True).active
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

    Default: the row already has a "reference" column; everything else becomes the payload.
    Example for a messaging robot:

        payload = {"phone": row["phone"], "name": row["name"], "message": row["message"]}
        return payload, str(row["protocol"]), 1
    """
    reference = row.get("reference")
    if reference is None or not str(reference).strip():
        raise ValueError("Row has no 'reference'.")
    payload = {key: value for key, value in row.items() if key not in ("reference", "priority")}
    return payload, str(reference).strip(), int(row.get("priority", 1))


def main() -> int:
    """Returns the exit code: 0 = all rows ok; 1 = some row failed or a general error."""
    setup_logging(process_suffix="Dispatcher")
    added = skipped = failed = 0
    exit_code = 0
    queue: Queue | None = None

    try:
        log.info("Starting Dispatcher...")
        config = init_all_settings()
        queue = Queue(queue_name=config["queue_name"], worker_id=config.get("worker_id"))
        set_queue(queue.queue_id)

        rows = get_source_data(config)
        log.info("Rows read from the source: %d. Target queue: %s", len(rows), config["queue_name"])

        for number, row in enumerate(rows, start=1):
            # Each row in its own try: one bad row does not stop the others.
            try:
                payload, reference, priority = build_queue_item(row)
                if queue.add_item(payload=payload, reference=reference, priority=priority,
                                  skip_if_reference_exists=True):
                    added += 1
                    log.info("Row %d: item added | Ref=%s", number, reference)
                else:
                    skipped += 1
                    log.info("Row %d: Ref=%s already exists in the queue, skipped.", number, reference)
            except Exception as e:
                failed += 1
                log.error("Row %d: failed to add item: %s", number, e)

        if failed:
            exit_code = 1

    except KeyboardInterrupt:
        log.warning("[INTERRUPTED] Dispatcher stopped by the user.")
        exit_code = 1
    except Exception as e:
        log.exception("[DISPATCHER ERROR] %s", e)
        exit_code = 1
    finally:
        if queue is not None:
            queue.close()  # closes the database connection
        log.info("Dispatcher finished | added=%d | skipped=%d | failed=%d | exit code %d",
                 added, skipped, failed, exit_code)
        shutdown_logging()

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
