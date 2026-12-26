# VoiceFlow

A voice and text AI assistant that runs on your own machine.

Microphone → **Whisper** (speech to text) → **Ollama** (LLM) → **Piper** (text to speech) → speakers

React + Tailwind CSS · FastAPI + WebSockets · MySQL

## Setup (Windows)

You need Python 3.11+, Node 20.19+, MySQL 8 and [Ollama](https://ollama.com/download).

**1. Model**

```powershell
ollama pull llama3.2:3b
```

**2. Database.** Choose one:

*The project's own database (simplest).* Needs MySQL Server 8.4 installed. In step 3, use the
`DATABASE_URL` below; `start.ps1` then creates and runs the database in `mysql-data`. It has no
password and accepts connections only from this computer, so use it for development only.

```
DATABASE_URL=mysql+pymysql://root@127.0.0.1:3307/voiceflow?charset=utf8mb4
```

*Your existing MySQL server.* Run this as root, with your own password:

```sql
CREATE DATABASE voiceflow CHARACTER SET utf8mb4;
CREATE USER 'voiceflow'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL ON voiceflow.* TO 'voiceflow'@'localhost';
```

**3. Backend**

```powershell
cd backend
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock.txt
copy .env.example .env   # then set DATABASE_URL and JWT_SECRET
```

URL-encode special characters in the database password (`@` becomes `%40`).

**4. Frontend**

```powershell
cd frontend
npm install
```

## Run

```powershell
powershell -ExecutionPolicy Bypass -File start.ps1
```

This starts the database (if it is the project's own), Ollama, the API and the web app, and skips
anything already running. To stop, close the API, web and MySQL windows.

Open http://localhost:5173. Tables and the four default assistants are created on first start.
API docs are at http://127.0.0.1:8000/docs.

To make yourself an admin, register in the app, then run this in `backend` and reload the page:

```powershell
.venv\Scripts\python -m app.make_admin you@example.com
```

The Whisper model and each Piper voice download the first time they are used, so the first
spoken reply is slow. After that, everything runs offline.

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest
```

Tests use temporary SQLite and fake AI models. Set `TEST_DATABASE_URL` to test on MySQL; use an
empty database, because its tables are dropped.

## Layout

| Path | Contents |
|---|---|
| `backend/app/routers/ws.py` | Real-time chat; the message protocol is documented at the top |
| `backend/app/services/` | `asr` (Whisper), `llm` (Ollama), `tts` (Piper), `memory` |
| `backend/app/routers/` | Auth, chat and admin REST APIs |
| `frontend/src/lib/useChat.js` | WebSocket client and audio playback |
| `frontend/src/pages/` | Dashboard, Chat, Settings, Admin |

## Notes

- **Memory:** the last 20 messages are sent as context. Long-term memory is off by default; when a
  user turns it on, facts are extracted from their messages. They can view and delete them in Settings.
- **Languages:** spoken replies cover English, Spanish, French, German, Italian, Portuguese, Hindi,
  Malayalam and Chinese. Add voices in `backend/app/services/tts.py`.
- **Accuracy and speed:** set `WHISPER_MODEL` (`small` is noticeably better for non-English speech)
  and `OLLAMA_MODEL` in `.env`.
- **Before deploying publicly:** serve over HTTPS (browsers require it for the microphone), add rate
  limiting to login and registration, and use Alembic for schema changes; `create_all` only creates
  missing tables.
