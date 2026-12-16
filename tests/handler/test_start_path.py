# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Univention GmbH

"""The handler started as a process, the way its image starts it."""

import http.server
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

HANDLER_DIR = Path(__file__).resolve().parents[2] / "handler"
SHIM_DIR = Path(__file__).resolve().parent / "sqlite_shim"
EVENTS_PATH = "/admin/realms/master/events"
TOKEN_PATH = "/realms/master/protocol/openid-connect/token"


class StubKeycloak(http.server.ThreadingHTTPServer):
    def __init__(self):
        super().__init__(("127.0.0.1", 0), StubKeycloakHandler)
        self.requests = []
        self.lock = threading.Lock()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}"

    def event_polls(self):
        with self.lock:
            return [r for r in self.requests if r["method"] == "GET" and r["path"].startswith(EVENTS_PATH + "?")]


class StubKeycloakHandler(http.server.BaseHTTPRequestHandler):
    def _record(self):
        length = int(self.headers.get("Content-Length") or 0)
        with self.server.lock:
            self.server.requests.append({
                "method": self.command,
                "path": self.path,
                "authorization": self.headers.get("Authorization"),
                "body": self.rfile.read(length).decode() if length else "",
            })

    def _reply(self, payload):
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self._record()
        self._reply({
            "access_token": "stub-access-token",
            "expires_in": 300,
            "refresh_token": "stub-refresh-token",
            "refresh_expires_in": 1800,
            "token_type": "Bearer",
        })

    def do_GET(self):
        self._record()
        self._reply([])

    def log_message(self, *args):
        pass


@pytest.fixture
def keycloak():
    server = StubKeycloak()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def sqlite_env(tmp_path):
    return {
        "PYTHONPATH": str(SHIM_DIR),
        "SHIM_SQLITE_URL": f"sqlite:///{tmp_path / 'handler.sqlite'}",
        "SHIM_REQUESTED_URL_FILE": str(tmp_path / "requested-url"),
    }


def keycloak_env(url):
    return {
        "KC_AUTH_URL": f"{url}/admin",
        "KC_USER": "admin",
        "KC_PASS": "stub-password",
        "KC_REALM": "master",
    }


def postgres_env():
    return {
        "POSTGRES_USER": "handler",
        "POSTGRES_PASSWORD": "p@ss word",
        "POSTGRES_DATABASE_NAME": "handler",
        "POSTGRES_HOST": "db.example",
        "POSTGRES_PORT": "5433",
    }


def mail_env():
    # The notifier builds its SMTP sender at start and asserts these are set.
    return {
        "MAIL_FROM": "no-reply@univention.test",
        "SMTP_USERNAME": "handler",
        "SMTP_PASSWORD": "stub-password",
    }


def start(env):
    # A clean environment, so nothing from the test process (conftest.py's SMTP variables) leaks in.
    full_env = {"PATH": os.environ["PATH"], "LOG_LEVEL": "DEBUG", **env}
    return subprocess.Popen(
        [sys.executable, "__main__.py"],
        cwd=HANDLER_DIR,
        env=full_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def wait_for(condition, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return False


@pytest.fixture
def running_handler(keycloak, sqlite_env):
    proc = start({**keycloak_env(keycloak.url),
                 **postgres_env(), **mail_env(), **sqlite_env})
    yield proc
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def output_of(proc):
    if proc.poll() is None:
        proc.terminate()
    return proc.communicate(timeout=10)[0]


def test_start_creates_tables_and_polls_keycloak(running_handler, keycloak, sqlite_env):
    assert wait_for(lambda: keycloak.event_polls()), output_of(running_handler)

    db_path = sqlite_env["SHIM_SQLITE_URL"].removeprefix("sqlite:///")
    with sqlite3.connect(db_path) as db:
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert tables == {"actions", "devices"}

    token_request, first_poll = keycloak.requests[0], keycloak.event_polls()[0]
    assert token_request["method"] == "POST"
    assert token_request["path"] == TOKEN_PATH
    assert "grant_type=password" in token_request["body"]
    assert "username=admin" in token_request["body"]
    assert "password=stub-password" in token_request["body"]
    assert "client_id=admin-cli" in token_request["body"]
    assert first_poll["authorization"] == "Bearer stub-access-token"
    assert "type=LOGIN_ERROR" in first_poll["path"]
    assert "max=10" in first_poll["path"]


def test_database_url_comes_from_postgres_env(running_handler, keycloak, sqlite_env):
    assert wait_for(lambda: keycloak.event_polls()), output_of(running_handler)

    requested = Path(sqlite_env["SHIM_REQUESTED_URL_FILE"]).read_text()
    assert requested == "postgresql+psycopg2://handler:p%40ss+word@db.example:5433/handler"
