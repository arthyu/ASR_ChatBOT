"""Uses a temporary SQLite file, or TEST_DATABASE_URL (all tables there are dropped)."""
import os
import tempfile

_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_dir.name}/test.db"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import User
from app.services import asr, llm, tts

if engine.dialect.name == "sqlite":
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c
    engine.dispose()


@pytest.fixture
def register(client):
    def _register(email="ann@example.com", admin=False):
        r = client.post("/api/auth/register",
                        json={"email": email, "name": "Ann", "password": "password123"})
        assert r.status_code == 201, r.text
        if admin:
            with SessionLocal() as db:
                db.get(User, r.json()["user"]["id"]).is_admin = True
                db.commit()
        return {"Authorization": f"Bearer {r.json()['access_token']}"}
    return _register


@pytest.fixture
def ai(monkeypatch):
    """Fake models. ai['prompts'] records what the LLM received."""
    state = {"prompts": [], "reply": ["Hello there, nice to meet you. ", "How are you today?"],
             "facts": []}

    async def stream_chat(messages, model="", temperature=0.7):
        state["prompts"].append(messages)
        for token in state["reply"]:
            if isinstance(token, Exception):
                raise token
            if callable(token):
                await token()
            else:
                yield token

    async def complete_json(messages, schema, model=""):
        return {"facts": state["facts"]}

    monkeypatch.setattr(llm, "stream_chat", stream_chat)
    monkeypatch.setattr(llm, "complete_json", complete_json)
    monkeypatch.setattr(asr, "transcribe", lambda audio, language="auto": ("Hola amigo", "es"))
    monkeypatch.setattr(tts, "synthesize", lambda text, voice, speed=1.0: f"{voice}|{speed}|{text}".encode())
    return state
