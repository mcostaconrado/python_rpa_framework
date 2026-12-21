"""Helper classes and functions used by the tests."""


class Item:
    """Minimal queue item for the State Machine tests."""
    def __init__(self, item_id: int):
        self.id = item_id
        self.reference = f"REF-{item_id}"
        self.specific_content = {}


class FakeQueue:
    """Fake queue: main only needs queue_id and close()."""
    queue_id = 1

    def __init__(self, **kwargs):
        pass

    def close(self):
        pass


def queue_rows(queue, reference_like: str):
    """(Reference, Status, RetryCount, ErrorMessage, Payload) of the queue items matching the Reference."""
    import pyodbc
    with pyodbc.connect(queue.conn_str) as conn:
        return conn.cursor().execute(
            "SELECT Reference, Status, RetryCount, ErrorMessage, Payload FROM dbo.QueueItems "
            "WHERE QueueId = ? AND Reference LIKE ? ORDER BY Id",
            (queue.queue_id, reference_like),
        ).fetchall()
