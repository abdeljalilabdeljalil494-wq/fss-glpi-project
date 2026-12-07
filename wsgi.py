"""Production WSGI entry point for Gunicorn."""
from app import app, init_db, start_background_tasks

# Gunicorn imports this module in its (single) worker process. Initialize the DB
# and run scheduled backups/automation there as well as in the built-in server.
init_db()
start_background_tasks()
