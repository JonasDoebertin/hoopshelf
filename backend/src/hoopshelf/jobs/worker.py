import logging
import sqlite3
import threading
from collections.abc import Callable, Mapping
from pathlib import Path

from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import (
    Job,
    JobAbandoned,
    claim_next_job,
    fail_job,
    finish_job,
    get_job,
    requeue_interrupted,
)
from hoopshelf.ingest.errors import IngestError

JobHandler = Callable[[sqlite3.Connection, Job], dict]

_LOOP_STOP_JOIN_SECONDS = 2.0
_ERROR_BACKOFF_SECONDS = 1.0

logger = logging.getLogger(__name__)


class Worker:
    def __init__(
        self,
        db_file: Path,
        handlers: Mapping[str, JobHandler],
        *,
        poll_seconds: float = 0.5,
        job_timeout_seconds: float = 900.0,
    ) -> None:
        self._db_file = db_file
        self._handlers = handlers
        self._poll_seconds = poll_seconds
        self._job_timeout_seconds = job_timeout_seconds
        self._wake_event = threading.Event()
        self._stop_event = threading.Event()
        self._loop_thread: threading.Thread | None = None
        self._unsettled: dict[str, str] = {}

    def start(self) -> None:
        if self._loop_thread is not None and self._loop_thread.is_alive():
            raise RuntimeError("Worker is already running")
        self._stop_event.clear()
        self._loop_thread = threading.Thread(
            target=self._loop, name="hoopshelf-worker", daemon=True
        )
        self._loop_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._wake_event.set()
        if self._loop_thread is not None:
            self._loop_thread.join(_LOOP_STOP_JOIN_SECONDS)
            if not self._loop_thread.is_alive():
                self._loop_thread = None

    def wake(self) -> None:
        self._wake_event.set()

    def run_pending(self) -> int:
        conn = connect(self._db_file)
        try:
            return self._drain(conn)
        finally:
            conn.close()

    def _loop(self) -> None:
        conn = connect(self._db_file)
        try:
            recovered = False
            while not self._stop_event.is_set():
                try:
                    if not recovered:
                        with transaction(conn):
                            requeue_interrupted(conn)
                        recovered = True
                    self._wake_event.clear()
                    self._drain(conn)
                    self._wake_event.wait(self._poll_seconds)
                except Exception:
                    logger.exception("Worker iteration failed, retrying")
                    self._stop_event.wait(_ERROR_BACKOFF_SECONDS)
        finally:
            conn.close()

    def _drain(self, conn: sqlite3.Connection) -> int:
        ran = 0
        while not self._stop_event.is_set():
            self._settle_unsettled(conn)
            with transaction(conn):
                job = claim_next_job(conn)
            if job is None:
                break
            self._run_job(conn, job)
            ran += 1
        return ran

    def _run_job(self, conn: sqlite3.Connection, job: Job) -> None:
        job_thread = threading.Thread(
            target=self._execute, args=(job,), name=f"hoopshelf-job-{job.id}", daemon=True
        )
        job_thread.start()
        job_thread.join(self._job_timeout_seconds)
        code = "timed_out" if job_thread.is_alive() else "internal_error"
        self._unsettled[job.id] = code
        self._settle_unsettled(conn)

    def _settle_unsettled(self, conn: sqlite3.Connection) -> None:
        """Fail every job that is still running although its thread ended or timed out."""
        for job_id, code in list(self._unsettled.items()):
            with transaction(conn):
                current = get_job(conn, job_id)
                if current is not None and current.state == "running":
                    fail_job(conn, job_id, code)
            del self._unsettled[job_id]

    def _execute(self, job: Job) -> None:
        conn = connect(self._db_file)
        try:
            try:
                result = self._handlers[job.kind](conn, job)
            except JobAbandoned:
                return
            except IngestError as error:
                self._record_failure(conn, job, error.code, error.params)
            except Exception:
                logger.exception("Job %s failed with an unexpected error", job.id)
                self._record_failure(conn, job, "internal_error", {})
            else:
                with transaction(conn):
                    finish_job(conn, job.id, result)
        except Exception:
            logger.exception("Job %s could not record its outcome", job.id)
        finally:
            conn.close()

    @staticmethod
    def _record_failure(conn: sqlite3.Connection, job: Job, code: str, params: dict) -> None:
        with transaction(conn):
            fail_job(conn, job.id, code, params)
