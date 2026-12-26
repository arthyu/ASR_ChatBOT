"""Real-time chat.

Client -> server
  {"type": "auth", "token"}                       first frame, required
  {"type": "text", "conversation_id", "text"}
  {"type": "voice", "conversation_id"}            followed by one binary frame of audio
  {"type": "stop"}                                interrupt the current reply

Server -> client
  ready | status(state) | user_message | token(text) | assistant_message | title
  audio(turn), followed by one binary WAV frame | notice(message) | error(message) | done
"""
import asyncio
import contextlib
import json
import logging
import time

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from ..config import settings
from ..db import SessionLocal
from ..models import Conversation, Message, User, now
from ..schemas import MessageOut
from ..security import user_from_token
from ..services import asr, llm, memory, tts

router = APIRouter()
log = logging.getLogger(__name__)
background: set[asyncio.Task] = set()


def _message_json(message: Message) -> dict:
    return MessageOut.model_validate(message).model_dump(mode="json")


class ChatSession:
    def __init__(self, ws: WebSocket, token: str):
        self.ws = ws
        self.token = token
        self.turn: asyncio.Task | None = None
        self.send_lock = asyncio.Lock()

    async def send(self, type_: str, **data) -> None:
        async with self.send_lock:
            await self.ws.send_json({"type": type_, **data})

    async def send_audio(self, wav: bytes) -> None:
        # Header and payload must stay adjacent.
        async with self.send_lock:
            await self.ws.send_json({"type": "audio"})
            await self.ws.send_bytes(wav)

    async def stop(self) -> None:
        if self.turn and not self.turn.done():
            self.turn.cancel()
            await asyncio.gather(self.turn, return_exceptions=True)

    async def start(self, conversation_id: int, text: str = "", audio: bytes | None = None) -> None:
        await self.stop()
        self.turn = asyncio.create_task(self._guarded(conversation_id, text, audio))

    async def _guarded(self, conversation_id: int, text: str, audio: bytes | None) -> None:
        try:
            await self.run_turn(conversation_id, text, audio)
            error = None
        except llm.LLMError as e:
            error = str(e)
        except WebSocketDisconnect:
            return
        except Exception:
            log.exception("Chat turn failed")
            error = "Something went wrong. Please try again."
        with contextlib.suppress(WebSocketDisconnect, RuntimeError):  # client has gone
            if error:
                await self.send("error", message=error)
            await self.send("done")

    def _load(self, db, conversation_id: int) -> tuple[User, Conversation] | None:
        # Checked every turn, so disabling an account takes effect on open sockets.
        user = user_from_token(self.token, db)
        conversation = db.get(Conversation, conversation_id)
        if not user or not conversation or conversation.user_id != user.id:
            return None
        return user, conversation

    async def run_turn(self, conversation_id: int, text: str, audio: bytes | None) -> None:
        with SessionLocal() as db:
            found = self._load(db, conversation_id)
            if not found:
                await self.send("error", message="Conversation not found")
                return
            preferred_language = found[0].language

        language = "" if preferred_language == "auto" else preferred_language
        if audio is not None:
            await self.send("status", state="transcribing")
            try:
                text, language = await run_in_threadpool(asr.transcribe, audio, preferred_language)
            except Exception:
                log.exception("Transcription failed")
                await self.send("error", message="Couldn't process that recording.")
                return
            if not text:
                await self.send("error", message="I didn't catch that. Please try again.")
                return
        text = text[: settings.max_message_chars]

        with SessionLocal() as db:
            found = self._load(db, conversation_id)
            if not found:
                return
            user, conversation = found
            first_message = conversation.title == "New conversation"
            message = Message(conversation_id=conversation.id, role="user", content=text,
                              source="voice" if audio is not None else "text", language=language)
            db.add(message)
            conversation.updated_at = now()
            if first_message:
                conversation.title = text[:60] + ("…" if len(text) > 60 else "")
            db.commit()
            title = conversation.title
            assistant = conversation.assistant
            prompt = memory.build_prompt(db, user, assistant, conversation.id, language)
            user_json = _message_json(message)

        await self.send("user_message", message=user_json, conversation_id=conversation_id)
        if first_message:
            await self.send("title", conversation_id=conversation_id, title=title)
        await self.send("status", state="thinking")
        await self._reply(user, assistant, conversation_id, prompt, language)

        if user.memory_enabled:
            task = asyncio.create_task(memory.remember(user.id, text, assistant.model))
            background.add(task)
            task.add_done_callback(background.discard)

    async def _reply(self, user: User, assistant, conversation_id: int, prompt: list[dict],
                     language: str) -> None:
        sentences: asyncio.Queue[str | None] = asyncio.Queue()
        voice = tts.pick_voice(user.voice, language) if user.auto_speak else None
        if user.auto_speak and not voice:
            await self.send("notice", message="No voice is available for this language yet.")
        speaker = asyncio.create_task(self._speak(sentences, voice, user.speech_speed)) if voice else None
        splitter = tts.SentenceSplitter()
        started, latency, reply = time.monotonic(), None, ""
        try:
            async for token in llm.stream_chat(prompt, assistant.model, assistant.temperature):
                if latency is None:
                    latency = round((time.monotonic() - started) * 1000)
                    await self.send("status", state="responding")
                reply += token
                await self.send("token", text=token)
                for sentence in splitter.feed(token):
                    sentences.put_nowait(sentence)
            sentences.put_nowait(splitter.flush())
            sentences.put_nowait(None)
        except BaseException:
            if speaker:
                speaker.cancel()
            raise
        finally:
            # Also runs when interrupted, so partial replies stay in the history.
            saved = self._save_reply(conversation_id, reply, language, latency)

        if not saved:
            if speaker:
                speaker.cancel()
            raise llm.LLMError("The model returned an empty reply. Please try again.")
        await self.send("assistant_message", message=saved)
        if speaker:
            try:
                await speaker
            except asyncio.CancelledError:
                speaker.cancel()
                raise

    def _save_reply(self, conversation_id: int, reply: str, language: str,
                    latency: int | None) -> dict | None:
        if not reply.strip():
            return None
        with SessionLocal() as db:
            conversation = db.get(Conversation, conversation_id)
            if not conversation:  # deleted mid-reply
                return None
            message = Message(conversation_id=conversation_id, role="assistant", content=reply.strip(),
                              language=language, latency_ms=latency)
            db.add(message)
            conversation.updated_at = now()
            db.commit()
            return _message_json(message)

    async def _speak(self, sentences: asyncio.Queue, voice: str, speed: float) -> None:
        while (sentence := await sentences.get()) is not None:
            try:
                wav = await run_in_threadpool(tts.synthesize, sentence, voice, speed)
            except Exception:
                log.exception("Speech synthesis failed")
                await self.send("notice", message="Voice output is unavailable right now.")
                return
            if wav:
                await self.send_audio(wav)


async def _authenticate(ws: WebSocket) -> str | None:
    """The token travels in the first frame, not the URL, to keep it out of access logs."""
    try:
        frame = json.loads(await asyncio.wait_for(ws.receive_text(), timeout=10))
        token = frame["token"] if frame["type"] == "auth" else ""
        with SessionLocal() as db:
            if isinstance(token, str) and user_from_token(token, db):
                return token
    except (asyncio.TimeoutError, KeyError, TypeError, ValueError):
        pass
    await ws.close(code=4401, reason="Not authenticated")
    return None


@router.websocket("/ws/chat")
async def chat(ws: WebSocket) -> None:
    await ws.accept()
    session = None
    try:
        token = await _authenticate(ws)
        if not token:
            return
        session = ChatSession(ws, token)
        await session.send("ready")
        while True:
            try:
                frame = json.loads(await ws.receive_text())
                kind = frame["type"]
                if kind == "stop":
                    await session.stop()
                    await session.send("done")
                elif kind == "text":
                    text = str(frame["text"]).strip()
                    if text:
                        await session.start(int(frame["conversation_id"]), text=text)
                elif kind == "voice":
                    conversation_id = int(frame["conversation_id"])
                    audio = await ws.receive_bytes()
                    if len(audio) > settings.max_audio_bytes:
                        await session.send("error", message="That recording is too long.")
                        await session.send("done")
                    else:
                        await session.start(conversation_id, audio=audio)
            except (KeyError, TypeError, ValueError):
                await session.send("error", message="Invalid message")
    except (WebSocketDisconnect, RuntimeError):
        pass  # RuntimeError: Starlette's error for using an already closed socket
    finally:
        if session:
            await session.stop()
