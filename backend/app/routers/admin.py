from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Assistant, Conversation, Message, User, now
from ..schemas import AssistantAdminOut, AssistantIn, UserAdminOut, UserAdminPatch, UserOut
from ..security import current_admin
from ..services import llm

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(current_admin)])


@router.get("/users")
def users(q: str = "", db: Session = Depends(get_db)) -> list[UserAdminOut]:
    query = (
        select(User, func.count(Conversation.id.distinct()), func.count(Message.id))
        .outerjoin(Conversation, Conversation.user_id == User.id)
        .outerjoin(Message, (Message.conversation_id == Conversation.id) & (Message.role == "user"))
        .group_by(User.id).order_by(User.id.desc()).limit(200)
    )
    if q := q.strip():
        query = query.where(User.email.icontains(q, autoescape=True)
                            | User.name.icontains(q, autoescape=True))
    result = []
    for user, conversations, messages in db.execute(query):
        item = UserAdminOut.model_validate(user)
        item.conversations, item.messages = conversations, messages
        result.append(item)
    return result


def _other_user(user_id: int, admin: User, db: Session) -> User:
    # Admins cannot change themselves, so at least one admin always remains.
    if user_id == admin.id:
        raise HTTPException(400, "You can't change or delete your own account here")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    return user


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserAdminPatch, admin: User = Depends(current_admin),
                db: Session = Depends(get_db)) -> UserOut:
    user = _other_user(user_id, admin, db)
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(user, key, value)
    db.commit()
    return user


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, admin: User = Depends(current_admin),
                db: Session = Depends(get_db)) -> None:
    db.delete(_other_user(user_id, admin, db))
    db.commit()


@router.get("/assistants")
def assistants(db: Session = Depends(get_db)) -> list[AssistantAdminOut]:
    return db.scalars(select(Assistant).order_by(Assistant.id)).all()


def _save(db: Session, assistant: Assistant) -> Assistant:
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "An assistant with this name already exists") from None
    return assistant


@router.post("/assistants", status_code=201)
def create_assistant(body: AssistantIn, db: Session = Depends(get_db)) -> AssistantAdminOut:
    assistant = Assistant(**body.model_dump())
    db.add(assistant)
    return _save(db, assistant)


@router.put("/assistants/{assistant_id}")
def update_assistant(assistant_id: int, body: AssistantIn,
                     db: Session = Depends(get_db)) -> AssistantAdminOut:
    assistant = db.get(Assistant, assistant_id)
    if not assistant:
        raise HTTPException(404, "Assistant not found")
    for key, value in body.model_dump().items():
        setattr(assistant, key, value)
    return _save(db, assistant)


@router.delete("/assistants/{assistant_id}", status_code=204)
def delete_assistant(assistant_id: int, db: Session = Depends(get_db)) -> None:
    assistant = db.get(Assistant, assistant_id)
    if not assistant:
        raise HTTPException(404, "Assistant not found")
    db.delete(assistant)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "This assistant has conversations. Disable it instead.") from None


@router.get("/analytics")
def analytics(days: int = 14, db: Session = Depends(get_db)) -> dict:
    days = min(max(days, 1), 90)
    today = now().date()
    first = today - timedelta(days=days - 1)
    day = func.date(Message.created_at)
    is_voice = case((Message.source == "voice", 1), else_=0)
    rows = {
        str(d): (total, int(voice or 0))
        for d, total, voice in db.execute(
            select(day, func.count(Message.id), func.sum(is_voice))
            .where(Message.role == "user", Message.created_at >= first).group_by(day)
        )
    }
    daily = []
    for i in range(days):
        key = str(first + timedelta(days=i))
        total, voice = rows.get(key, (0, 0))
        daily.append({"date": key, "text": total - voice, "voice": voice})

    by_assistant = db.execute(
        select(Assistant.name, func.count(Message.id))
        .outerjoin(Conversation, Conversation.assistant_id == Assistant.id)
        .outerjoin(Message, (Message.conversation_id == Conversation.id) & (Message.role == "user"))
        .group_by(Assistant.id, Assistant.name).order_by(func.count(Message.id).desc())
    ).all()
    active = db.scalar(
        select(func.count(Conversation.user_id.distinct()))
        .join(Message, Message.conversation_id == Conversation.id)
        .where(Message.created_at >= now() - timedelta(days=7))
    )
    latency = db.scalar(select(func.avg(Message.latency_ms)).where(Message.created_at >= first))
    return {
        "users": db.scalar(select(func.count(User.id))),
        "active_users_7d": active,
        "conversations": db.scalar(select(func.count(Conversation.id))),
        "messages": db.scalar(select(func.count(Message.id)).where(Message.role == "user")),
        "avg_response_ms": round(latency) if latency is not None else None,
        "daily": daily,
        "by_assistant": [{"name": name, "messages": count} for name, count in by_assistant],
    }


@router.get("/models")
async def models() -> dict:
    try:
        return {"default": settings.ollama_model, "models": await llm.list_models(), "error": None}
    except llm.LLMError as e:
        return {"default": settings.ollama_model, "models": [], "error": str(e)}
