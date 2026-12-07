import importlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


class ProductionDeploymentConfigTest(unittest.TestCase):
    def test_gunicorn_uses_one_process_with_bounded_thread_concurrency(self):
        """Process-local stock locks/caches require a single worker process."""
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        command_line = next(
            line.removeprefix("CMD ")
            for line in dockerfile.splitlines()
            if line.startswith("CMD [") and "gunicorn" in line
        )
        command = json.loads(command_line)

        self.assertIn("--worker-class=gthread", command)
        self.assertIn("--workers=1", command)
        self.assertIn("--threads=32", command)

    def test_gunicorn_entry_point_starts_scheduled_operations(self):
        """Automatic backups and scheduled rounds must also run under Gunicorn."""
        import app as application

        previous_wsgi = sys.modules.pop("wsgi", None)
        try:
            with patch.object(application, "init_db") as initialize_db, patch.object(
                application, "start_background_tasks"
            ) as start_tasks:
                importlib.import_module("wsgi")

            initialize_db.assert_called_once_with()
            start_tasks.assert_called_once_with()
        finally:
            sys.modules.pop("wsgi", None)
            if previous_wsgi is not None:
                sys.modules["wsgi"] = previous_wsgi

    def test_background_task_start_is_idempotent(self):
        import app as application

        with patch.object(application, "_SCHEDULER_THREAD", None), patch.object(
            application.threading, "Thread"
        ) as thread_factory:
            thread = thread_factory.return_value
            thread.is_alive.return_value = True

            self.assertTrue(application.start_background_tasks())
            self.assertFalse(application.start_background_tasks())

        thread_factory.assert_called_once()
        thread.start.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
