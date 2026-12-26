"""Prompt building (short-term memory) and fact extraction (long-term memory)."""
import logging

from sqlalchemy import select

from ..config import settings
from ..db import SessionLocal
from ..models import Assistant, Memory, Message, User
from . import llm

log = logging.getLogger(__name__)
MAX_MEMORIES = 50

LANGUAGE_NAMES = {
    "en": "English", "es": "Spanish", "fr": "French", "de": "German", "it": "Italian",
    "pt": "Portuguese", "hi": "Hindi", "ml": "Malayalam", "zh": "Chinese",
}

STYLE = (
    "Your replies may be read aloud, so write the way a person speaks: be concise and "
    "avoid tables, emoji and heavy formatting. Put code in fenced code blocks."
)

FACTS_SCHEMA = {
    "type": "object",
    "properties": {"facts": {"type": "array", "items": {"type": "string"}}},
    "required": ["facts"],
}


def build_prompt(db, user: User, assistant: Assistant, conversation_id: int, language: str) -> list[dict]:
    system = [assistant.system_prompt, STYLE, f"The user's name is {user.name}."]
    if user.language != "auto":
        name = LANGUAGE_NAMES.get(user.language, user.language)
        system.append(f"The user's preferred language is {name}. Reply in it unless asked otherwise.")
    elif language in LANGUAGE_NAMES:
        system.append(f"The user is speaking {LANGUAGE_NAMES[language]}. Reply in the same language.")
    else:
        system.append("Reply in the language the user writes in.")

    if user.memory_enabled:
        facts = db.scalars(
            select(Memory.content).where(Memory.user_id == user.id).order_by(Memory.id)
        ).all()
        if facts:
            system.append(
                "Known facts about the user from earlier conversations. Use them only when "
                "relevant:\n" + "\n".join(f"- {fact}" for fact in facts)
            )

    recent = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.id.desc())
        .limit(settings.context_messages)
    ).all()
    history = [{"role": m.role, "content": m.content} for m in reversed(recent)]
    return [{"role": "system", "content": "\n\n".join(system)}, *history]


async def remember(user_id: int, text: str, model: str = "") -> None:
    """Save lasting facts from a user message. Best effort: failure never affects the chat."""
    try:
        with SessionLocal() as db:
            known = db.scalars(select(Memory.content).where(Memory.user_id == user_id)).all()
        if len(known) >= MAX_MEMORIES:
            return
        prompt = (
            "Extract lasting personal facts the user states about themselves (job, location, "
            "goals, preferences, relationships). Ignore questions, requests and temporary "
            "details. Never include passwords, financial or health information. Start each fact "
            'with "The user", and never guess gender: do not write he or she. Return {"facts": []} if there are none.\n'
            "Already known:\n" + ("\n".join(f"- {k}" for k in known) or "(nothing)")
        )
        result = await llm.complete_json(
            [{"role": "system", "content": prompt}, {"role": "user", "content": text}],
            FACTS_SCHEMA, model,
        )
        seen = {k.lower() for k in known}
        with SessionLocal() as db:
            user = db.get(User, user_id)
            # The user may have switched memory off while the model was running.
            if not user or not user.memory_enabled:
                return
            for fact in result.get("facts", [])[:3]:
                fact = str(fact).strip()[:500]
                if fact and fact.lower() not in seen:
                    seen.add(fact.lower())
                    db.add(Memory(user_id=user_id, content=fact))
            db.commit()
    except Exception:
        log.warning("Memory extraction failed", exc_info=True)
