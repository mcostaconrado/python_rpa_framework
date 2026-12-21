"""
End of the run: runs ONCE, after the last item, BEFORE the applications are closed.
Use it for whatever comes after the transactions: a report, an e-mail, a message, a file.
"""
import logging

from framework_core import AppContext, RunSummary

log = logging.getLogger(__name__)


def end_process(summary: RunSummary, config: dict, apps: AppContext) -> None:
    """
    summary: what happened in THIS run.
      - summary.items:          one ItemResult per processed item (reference, outcome, queue_status,
                                error_message, screenshots, duration_seconds)
      - summary.successes / business_exceptions / system_exceptions / invalid_items
      - summary.needs_review:   items left IN_PROGRESS (status not recorded): check them by hand
      - summary.errors:         errors that stopped the run (INIT, GET_TRANSACTION, ...)
      - summary.end_reason:     QueueEmpty, InitError, ConsecutiveSystemExceptions, ...
      - summary.counts, summary.text()
    apps: the systems are still open here (they may be broken if the run stopped because of them).

    Runs even when the run stopped because of an error (not after Ctrl+C). An exception here gives
    exit code 1 but never skips the cleanup. Error messages may contain personal data (LGPD).
    """
    log.info("[EndProcess] Run summary:\n%s", summary.text())

    # Example: warn someone when items need manual review
    # if summary.needs_review or summary.errors:
    #     send_report(summary.text())
