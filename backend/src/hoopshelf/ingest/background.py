"""Work on the whole library that runs in the background after a start."""

import logging
import sqlite3
import threading
import time
from collections.abc import Callable, Iterable
from contextlib import closing

from hoopshelf.db.connection import connect
from hoopshelf.paths import Paths

_STOP_JOIN_SECONDS = 2.0

logger = logging.getLogger(__name__)

LibraryTask = Callable[[sqlite3.Connection, Paths, threading.Event], None]


class LibraryUpkeep:
    """Runs the tasks one after the other; one that fails does not keep the next from running."""

    def __init__(self, paths: Paths, tasks: Iterable[LibraryTask]) -> None:
        self._paths = paths
        self._tasks = tuple(tasks)
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, name="hoopshelf-upkeep", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self.join(_STOP_JOIN_SECONDS)

    def join(self, timeout: float) -> None:
        if self._thread.ident is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        for task in self._tasks:
            if self._stop_event.is_set():
                return
            try:
                with closing(connect(self._paths.db_file)) as conn:
                    task(conn, self._paths, self._stop_event)
            except Exception:
                logger.exception("Background task %s failed", task.__name__)


def one_at_a_time(
    ids: Iterable[int],
    work: Callable[[int], None],
    stop_event: threading.Event,
    *,
    failure_message: str,
) -> None:
    """Work on one row after the other, resting as long as each one took.

    The rests keep the app quick while a large library is worked on.
    """
    for row_id in ids:
        if stop_event.is_set():
            return
        started = time.monotonic()
        try:
            work(row_id)
        except Exception:
            logger.warning(failure_message, row_id, exc_info=True)
        stop_event.wait(time.monotonic() - started)
