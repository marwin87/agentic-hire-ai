"""A throwaway Docker stack with demo data, for the project page screenshots.

    uv run --project backend python scripts/demo_stack.py up     # build, start, create the demo account
    uv run --project backend python scripts/demo_stack.py down   # remove containers and volumes

It is a separate compose project (own containers, ports and volumes) configured from
.env.example, so the real .env, database and CV files are never read or touched.
The .env.example keys are fake: agent runs cannot reach a model and have to be
replayed in the browser (see screenshots.replay_stream).
"""

import json
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

import screenshots

PROJECT: str = "agentic-hire-ai-demo"
WEB_URL: str = "http://localhost:3310"
API_URL: str = "http://localhost:8310"
PASSWORD: str = "Demo-Password-123"

# !override replaces the port lists (compose would otherwise add to them), and the CV
# volume takes the place of the ./data/cv bind mount. OrioSearch points at the API
# itself: the dashboard only checks that something answers.
OVERRIDE: str = f"""
services:
  db:
    container_name: {PROJECT}-db
    ports: !override ["5462:5432"]
  api:
    container_name: {PROJECT}-api
    env_file: !override ["{screenshots.ROOT / ".env.example"}"]
    ports: !override ["8310:8000"]
    environment:
      AGENTIC_HIRE_ORIOSEARCH_BASE_URL: http://localhost:8000
      AGENTIC_HIRE_LOG_LEVEL: INFO
    volumes:
      - demo_cv:/app/data/cv
  frontend:
    container_name: {PROJECT}-frontend
    ports: !override ["3310:3000"]
volumes:
  demo_cv:
"""


def compose(*args: str, stdin: str | None = None) -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        override = Path(temp_dir) / "override.yml"
        override.write_text(OVERRIDE)
        subprocess.run(
            ["docker", "compose", "-p", PROJECT, "--env-file", ".env.example"]
            + ["-f", "docker-compose.yml", "-f", str(override), *args],
            cwd=screenshots.ROOT,
            input=stdin,
            text=True,
            check=True,
        )


def signup() -> None:
    body = {
        "email": screenshots.EMAIL,
        "password": PASSWORD,
        "password_confirm": PASSWORD,
    }
    request = urllib.request.Request(
        f"{API_URL}/api/signup",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(request, timeout=30)
    except urllib.error.HTTPError as error:
        if error.code not in (400, 409):  # the account is already there
            raise


def seed() -> None:
    signup()
    script = (screenshots.ROOT / "backend" / "scripts" / "demo_seed.py").read_text()
    data = json.dumps({"email": screenshots.EMAIL, "jobs": screenshots.JOBS})
    compose("exec", "-T", "api", "python", "-", data, stdin=script)


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "up":
        compose("up", "-d", "--build", "--wait")
        seed()
        print(f"{WEB_URL}  {screenshots.EMAIL} / {PASSWORD}")
    elif command == "down":
        compose("down", "-v")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
