from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, PlainSerializer

from .services.tts import VOICES

# Stored as naive UTC; sent with an explicit offset so browsers convert correctly.
UTC = Annotated[
    datetime, PlainSerializer(lambda d: d.replace(tzinfo=timezone.utc).isoformat(), return_type=str)
]


def _bcrypt_limit(value: str) -> str:
    if len(value.encode()) > 72:
        raise ValueError("Password must be at most 72 bytes")
    return value


def _known_voice(value: str) -> str:
    if value != "auto" and value not in VOICES:
        raise ValueError("Unknown voice")
    return value


NewPassword = Annotated[str, Field(min_length=8), AfterValidator(_bcrypt_limit)]
Voice = Annotated[str, AfterValidator(_known_voice)]
Name = Annotated[str, Field(min_length=1, max_length=100)]
Language = Annotated[str, Field(pattern=r"^(auto|[a-z]{2,3})$")]


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterIn(BaseModel):
    email: EmailStr
    name: Name
    password: NewPassword


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(Output):
    id: int
    email: str
    name: str
    is_admin: bool
    is_active: bool
    created_at: UTC
    language: str
    voice: str
    speech_speed: float
    auto_speak: bool
    memory_enabled: bool


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileIn(Input):
    name: Name | None = None
    language: Language | None = None
    voice: Voice | None = None
    speech_speed: float | None = Field(None, ge=0.5, le=2.0)
    auto_speak: bool | None = None
    memory_enabled: bool | None = None


class PasswordIn(BaseModel):
    current_password: str
    new_password: NewPassword


class AssistantOut(Output):
    id: int
    name: str
    description: str
    icon: str


class AssistantAdminOut(AssistantOut):
    system_prompt: str
    model: str
    temperature: float
    is_active: bool


class AssistantIn(Input):
    name: Name
    description: str = Field("", max_length=300)
    icon: str = Field("sparkles", max_length=30)
    system_prompt: str = Field(min_length=1, max_length=8000)
    model: str = Field("", max_length=100)
    temperature: float = Field(0.7, ge=0, le=2)
    is_active: bool = True


class ConversationIn(BaseModel):
    assistant_id: int


class ConversationPatch(Input):
    title: str = Field(min_length=1, max_length=200)


class ConversationOut(Output):
    id: int
    title: str
    created_at: UTC
    updated_at: UTC
    assistant: AssistantOut


class MessageOut(Output):
    id: int
    role: str
    content: str
    source: str
    language: str
    created_at: UTC


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class MemoryIn(Input):
    content: str = Field(min_length=1, max_length=500)


class MemoryOut(Output):
    id: int
    content: str
    created_at: UTC


class SpeechIn(Input):
    text: str = Field(min_length=1, max_length=8000)
    voice: Voice = "auto"
    speed: float = Field(1.0, ge=0.5, le=2.0)
    language: str = "en"


class UserAdminPatch(BaseModel):
    is_active: bool | None = None
    is_admin: bool | None = None


class UserAdminOut(UserOut):
    conversations: int = 0
    messages: int = 0
