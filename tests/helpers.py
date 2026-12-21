"""Classes e funções auxiliares usadas pelos testes."""


class Item:
    """Item de fila mínimo para os testes da State Machine."""
    def __init__(self, item_id: int):
        self.id = item_id
        self.reference = f"REF-{item_id}"
        self.specific_content = {}


class FakeQueue:
    """Fila falsa: o main só precisa do queue_id e do close()."""
    queue_id = 1

    def __init__(self, **kwargs):
        pass

    def close(self):
        pass


def queue_rows(queue, reference_like: str):
    """(Reference, Status, RetryCount, ErrorMessage) dos itens da fila com a Reference informada."""
    import pyodbc
    with pyodbc.connect(queue.conn_str) as conn:
        return conn.cursor().execute(
            "SELECT Reference, Status, RetryCount, ErrorMessage, Payload FROM dbo.QueueItems "
            "WHERE QueueId = ? AND Reference LIKE ? ORDER BY Id",
            (queue.queue_id, reference_like),
        ).fetchall()
