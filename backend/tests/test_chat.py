import asyncio
import time

import pytest
from starlette.websockets import WebSocketDisconnect

from app.services.llm import LLMError
from app.services.tts import SentenceSplitter, pick_voice, speakable
from tests.test_api import new_chat


def connect(client, auth):
    ws = client.websocket_connect("/ws/chat")
    return ws, {"type": "auth", "token": auth["Authorization"].removeprefix("Bearer ")}


def read_until(ws, kind):
    """Collect events (and audio) up to and including the first `kind`."""
    events, audio = [], []
    while True:
        event = ws.receive_json()
        events.append(event)
        if event["type"] == "audio":
            audio.append(ws.receive_bytes().decode())
        if event["type"] == kind:
            return events, audio


def text(chat, content="Hi"):
    return {"type": "text", "conversation_id": chat, "text": content}


def test_text_turn(client, register, ai):
    auth = register()
    chat = new_chat(client, auth)
    ctx, hello = connect(client, auth)
    with ctx as ws:
        ws.send_json(hello)
        ws.send_json(text(chat))
        events, audio = read_until(ws, "done")
        ws.send_json(text(chat, "Second"))
        read_until(ws, "done")
    kinds = [e["type"] for e in events]
    assert kinds.index("user_message") < kinds.index("token") < kinds.index("assistant_message")
    assert audio[0].startswith("en_US-lessac-medium|1.0|Hello there")
    # Short-term memory: the second prompt contains the first exchange.
    assert [m["content"] for m in ai["prompts"][1][1:]] == [
        "Hi", "Hello there, nice to meet you. How are you today?", "Second"]
    saved = client.get(f"/api/conversations/{chat}", headers=auth).json()
    assert saved["title"] == "Hi" and len(saved["messages"]) == 4


def test_voice_turn_replies_in_spoken_language(client, register, ai):
    auth = register(admin=True)
    chat = new_chat(client, auth)
    ctx, hello = connect(client, auth)
    with ctx as ws:
        ws.send_json(hello)
        ws.send_json({"type": "voice", "conversation_id": chat})
        ws.send_bytes(b"audio")
        events, audio = read_until(ws, "done")
    message = next(e for e in events if e["type"] == "user_message")["message"]
    assert (message["content"], message["source"], message["language"]) == ("Hola amigo", "voice", "es")
    assert audio[0].startswith("es_ES")
    assert "Spanish" in ai["prompts"][0][0]["content"]
    stats = client.get("/api/admin/analytics", headers=auth).json()
    assert stats["daily"][-1]["voice"] == 1 and stats["by_assistant"][0]["messages"] == 1
    assert client.get("/api/dashboard", headers=auth).json()["voice_messages"] == 1
    assert client.get("/api/admin/users", headers=auth).json()[0]["messages"] == 1


def test_stop_keeps_partial_reply(client, register, ai):
    ai["reply"] = ["Partial answer", lambda: asyncio.sleep(30), "never"]
    auth = register()
    chat = new_chat(client, auth)
    ctx, hello = connect(client, auth)
    with ctx as ws:
        ws.send_json(hello)
        ws.send_json(text(chat))
        read_until(ws, "token")
        ws.send_json({"type": "stop"})
        read_until(ws, "done")
    messages = client.get(f"/api/conversations/{chat}", headers=auth).json()["messages"]
    assert messages[-1]["content"] == "Partial answer"


def test_llm_error_is_reported_and_socket_survives(client, register, ai):
    ai["reply"] = [LLMError("Can't reach Ollama.")]
    auth = register()
    chat = new_chat(client, auth)
    ctx, hello = connect(client, auth)
    with ctx as ws:
        ws.send_json(hello)
        ws.send_json(text(chat))
        events, _ = read_until(ws, "done")
        assert {"type": "error", "message": "Can't reach Ollama."} in events
        ai["reply"] = ["Back again."]
        ws.send_json(text(chat))
        assert "assistant_message" in [e["type"] for e in read_until(ws, "done")[0]]


def test_socket_rejects_bad_token_and_foreign_chat(client, register, ai):
    ann, bob = register(), register("bob@example.com")
    chat = new_chat(client, ann)
    with client.websocket_connect("/ws/chat") as ws:
        ws.send_json({"type": "auth", "token": "junk"})
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
        assert e.value.code == 4401
    ctx, hello = connect(client, bob)
    with ctx as ws:
        ws.send_json(hello)
        ws.send_json(text(chat))
        events, _ = read_until(ws, "done")
        assert "error" in [e["type"] for e in events]
        ws.send_json({"type": "text"})
        assert ws.receive_json()["message"] == "Invalid message"
    assert ai["prompts"] == []


@pytest.mark.parametrize("enabled", [True, False])
def test_long_term_memory_is_opt_in(client, register, ai, enabled):
    ai["facts"] = ["Ann lives in Kochi."]
    auth = register()
    client.patch("/api/me", json={"memory_enabled": enabled}, headers=auth)
    ctx, hello = connect(client, auth)
    with ctx as ws:
        ws.send_json(hello)
        ws.send_json(text(new_chat(client, auth), "I live in Kochi"))
        read_until(ws, "done")
        deadline = time.time() + (5 if enabled else 0.3)
        while time.time() < deadline and not client.get("/api/memories", headers=auth).json():
            time.sleep(0.05)
        ws.send_json(text(new_chat(client, auth), "Where do I live?"))
        read_until(ws, "done")
    assert ("Ann lives in Kochi." in ai["prompts"][1][0]["content"]) is enabled


def test_speech_helpers():
    s = SentenceSplitter(min_chars=5)
    assert s.feed("Pi is 3.14 ok") == []
    assert s.feed(" yes. Next one") == ["Pi is 3.14 ok yes. "]
    assert s.flush() == "Next one"
    assert s.feed("```py\nprint(1)\nprint(2)\n") == []
    assert speakable("# Hi **you**\n- see [docs](http://x.y)\n```py\ncode\n```") == "Hi you see docs"
    assert pick_voice("en_US-ryan-medium", "en") == "en_US-ryan-medium"
    assert pick_voice("en_US-ryan-medium", "fr") == "fr_FR-siwis-medium"
    assert pick_voice("auto", "ja") is None
