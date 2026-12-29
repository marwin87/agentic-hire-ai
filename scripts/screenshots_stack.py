"""Starts Olibilo for screenshots.py: backend + frontend on a temporary database. Usage: <frontend port> <backend port>.

Stops both when it is terminated. Never touches the real database (SHOTS_DATA_DIR is a fresh temp folder).
"""

import json
import os
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    web_port, api_port = sys.argv[1], sys.argv[2]
    data_dir = os.environ["SHOTS_DATA_DIR"]
    backend_env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{data_dir}/olibilo.db",
        "JWT_SECRET": secrets.token_urlsafe(
            48
        ),  # throw-away: the database is temporary too
        "ENVIRONMENT": "development",
        "ALLOWED_ORIGINS": json.dumps([f"http://127.0.0.1:{web_port}"]),
    }
    uv = ["uv", "run", "--project", str(ROOT / "backend")]
    subprocess.run(
        [*uv, "alembic", "upgrade", "head"],
        cwd=ROOT / "backend",
        env=backend_env,
        check=True,
    )

    def start_web() -> subprocess.Popen[bytes]:
        return subprocess.Popen(
            ["npm", "run", "dev", "--", "-p", web_port, "-H", "127.0.0.1"],
            cwd=ROOT / "frontend",
            env={**os.environ, "NEXT_PUBLIC_API_URL": f"http://127.0.0.1:{api_port}"},
            start_new_session=True,  # npm starts next as a child: stop the whole group
        )

    api = subprocess.Popen(
        [*uv, "uvicorn", "app.main:app", "--port", api_port, "--log-level", "warning"],
        cwd=ROOT / "backend",
        env=backend_env,
        start_new_session=True,
    )
    web = start_web()
    procs = [api, web]

    def stop(*_: object) -> None:
        for p in procs:
            try:
                os.killpg(
                    p.pid, signal.SIGKILL
                )  # nothing to save: the data is a temp folder
            except (
                ProcessLookupError,
                PermissionError,
            ):  # already gone (macOS: a zombie leader)
                pass
        sys.exit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    # `next dev` sometimes exits on its own (it prints an upgrade notice and stops): start it again.
    # If the backend dies we stop too, and the runner notices.
    while api.poll() is None:
        if web.poll() is not None:
            web = start_web()
            procs[1] = web
        time.sleep(0.5)
    stop()


if __name__ == "__main__":
    main()
