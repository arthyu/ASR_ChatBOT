"""Assistants, conversations, memories, voices and the user dashboard."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Assistant, Conversation, Memory, Message, User, now
from ..schemas import (
    AssistantOut, ConversationDetail, ConversationIn, ConversationOut, ConversationPatch,
    MemoryIn, MemoryOut, MessageOut, SpeechIn,
)
from ..security import current_user
from ..services import tts
from ..services.memory import MAX_MEMORIES

router = APIRouter(prefix="/api", tags=["chat"])


def owned_conversation(db: Session, user: User, conversation_id: int) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if not conversation or conversation.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    return conversation


@router.get("/assistants")
def assistants(_: User = Depends(current_user), db: Session = Depends(get_db)) -> list[AssistantOut]:
    return db.scalars(select(Assistant).where(Assistant.is_active).order_by(Assistant.id)).all()


@router.get("/conversations")
def list_conversations(q: str = "", limit: int = 100, user: User = Depends(current_user),
                       db: Session = Depends(get_db)) -> list[ConversationOut]:
    query = select(Conversation).where(Conversation.user_id == user.id)
    if q := q.strip():
        matches = select(Message.conversation_id).where(Message.content.icontains(q, autoescape=True))
        query = query.where(or_(Conversation.title.icontains(q, autoescape=True),
                                Conversation.id.in_(matches)))
    query = query.order_by(Conversation.updated_at.desc()).limit(min(max(limit, 1), 200))
    return db.scalars(query).all()


@router.post("/conversations", status_code=201)
def create_conversation(body: ConversationIn, user: User = Depends(current_user),
                        db: Session = Depends(get_db)) -> ConversationOut:
    assistant = db.get(Assistant, body.assistant_id)
    if not assistant or not assistant.is_active:
        raise HTTPException(404, "Assistant not found")
    conversation = Conversation(user_id=user.id, assistant=assistant)
    db.add(conversation)
    db.commit()
    return conversation


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: int, user: User = Depends(current_user),
                     db: Session = Depends(get_db)) -> ConversationDetail:
    conversation = owned_conversation(db, user, conversation_id)
    messages = db.scalars(
        select(Message).where(Message.conversation_id == conversation.id).order_by(Message.id)
    ).all()
    return ConversationDetail(
        **ConversationOut.model_validate(conversation).model_dump(exclude={"created_at", "updated_at"}),
        created_at=conversation.created_at, updated_at=conversation.updated_at,
        messages=[MessageOut.model_validate(m) for m in messages],
    )


@router.patch("/conversations/{conversation_id}")
def rename_conversation(conversation_id: int, body: ConversationPatch,
                        user: User = Depends(current_user),
                        db: Session = Depends(get_db)) -> ConversationOut:
    conversation = owned_conversation(db, user, conversation_id)
    conversation.title = body.title
    db.commit()
    return conversation


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: int, user: User = Depends(current_user),
                        db: Session = Depends(get_db)) -> None:
    db.delete(owned_conversation(db, user, conversation_id))
    db.commit()


@router.get("/memories")
def list_memories(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[MemoryOut]:
    return db.scalars(select(Memory).where(Memory.user_id == user.id).order_by(Memory.id.desc())).all()


@router.post("/memories", status_code=201)
def add_memory(body: MemoryIn, user: User = Depends(current_user),
               db: Session = Depends(get_db)) -> MemoryOut:
    count = db.scalar(select(func.count(Memory.id)).where(Memory.user_id == user.id))
    if count >= MAX_MEMORIES:
        raise HTTPException(400, f"You can store up to {MAX_MEMORIES} memories")
    memory = Memory(user_id=user.id, content=body.content)
    db.add(memory)
    db.commit()
    return memory


@router.delete("/memories", status_code=204)
def clear_memories(user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    db.execute(delete(Memory).where(Memory.user_id == user.id))
    db.commit()


@router.delete("/memories/{memory_id}", status_code=204)
def delete_memory(memory_id: int, user: User = Depends(current_user),
                  db: Session = Depends(get_db)) -> None:
    memory = db.get(Memory, memory_id)
    if not memory or memory.user_id != user.id:
        raise HTTPException(404, "Memory not found")
    db.delete(memory)
    db.commit()


@router.get("/voices")
def voices(_: User = Depends(current_user)) -> list[dict]:
    return [{"id": k, "label": label, "language": lang} for k, (label, lang) in tts.VOICES.items()]


@router.post("/speech")
def speech(body: SpeechIn, _: User = Depends(current_user)) -> Response:
    """Speak arbitrary text: voice previews and replaying old messages."""
    voice = tts.pick_voice(body.voice, body.language)
    if not voice:
        raise HTTPException(422, "No voice is available for this language")
    try:
        audio = tts.synthesize(body.text, voice, body.speed)
    except Exception:
        raise HTTPException(503, "Speech synthesis is unavailable") from None
    if not audio:
        raise HTTPException(422, "Nothing to read aloud")
    return Response(audio, media_type="audio/wav")


@router.get("/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    mine = Conversation.user_id == user.id
    sent = (
        select(func.count(Message.id)).join(Conversation, Conversation.id == Message.conversation_id)
        .where(mine, Message.role == "user")
    )
    return {
        "conversations": db.scalar(select(func.count(Conversation.id)).where(mine)),
        "messages": db.scalar(sent),
        "voice_messages": db.scalar(sent.where(Message.source == "voice")),
        "messages_this_week": db.scalar(sent.where(Message.created_at >= now() - timedelta(days=7))),
        "memories": db.scalar(select(func.count(Memory.id)).where(Memory.user_id == user.id)),
    }
