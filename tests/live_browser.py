"""Opt-in real browser and Gemini check using an isolated PostgreSQL schema."""
import os
from datetime import UTC, datetime
import subprocess
import socket
import time
from urllib.request import urlopen
from pathlib import Path

from app import chat_api, db, mcp_server
from app.seed import seed_catalogue


def test_browser_workflow(http_server, monkeypatch):
    monkeypatch.setattr(mcp_server, "commerce_now", lambda: datetime.now(UTC))
    monkeypatch.setattr(chat_api, "commerce_now", lambda: datetime.now(UTC))
    with db.session_factory()() as session:
        assert seed_catalogue(session, Path('data/raw')) == (120, 3000)
    run_browser(http_server)


def run_browser(http_server, script_env=None):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    web = f'http://127.0.0.1:{port}'
    process = subprocess.Popen(['npm', 'run', 'dev', '--', '--port', str(port), '--strictPort'], cwd='frontend',
                               env=os.environ | {'VITE_API_PROXY_TARGET': http_server},
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                with urlopen(web, timeout=1):
                    break
            except OSError:
                if process.poll() is not None:
                    raise AssertionError('Vite stopped before browser test')
                time.sleep(0.1)
        else:
            raise AssertionError('Vite did not start')
        result = subprocess.run(['node', 'frontend/e2e.mjs'],
                                env=os.environ | {'TWIGGY_TEST_WEB_BASE': web} | (script_env or {}),
                                text=True, capture_output=True, timeout=220)
    finally:
        process.terminate()
        process.wait(timeout=10)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Desktop signup' in result.stdout
    assert 'Mobile menu' in result.stdout
