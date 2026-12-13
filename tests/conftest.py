import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kochbuch"))
sys.path.insert(0, str(Path(__file__).resolve().parent))


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("KOCHBUCH_DATEN", str(tmp_path))
    monkeypatch.setenv("KOCHBUCH_TIMER_SCHLEIFE", "0")
    monkeypatch.delenv("SUPERVISOR_TOKEN", raising=False)
    import importlib

    import app.main as main

    importlib.reload(main)
    import httpx
    from fastapi.testclient import TestClient

    # Tests gehen nie ins Internet: Web-Bilder sind standardmäßig „nicht erreichbar“.
    main.app.state.bild_transport = httpx.MockTransport(lambda req: httpx.Response(404))

    with TestClient(main.app) as c:
        yield c
