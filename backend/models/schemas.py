from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, PrivateAttr, StrictBool, StringConstraints

from services.dialects import Dialect

VoiceID = Annotated[
    str, StringConstraints(pattern=r"^(voxcpm_[0-9a-f]{12}|voxcpm_design|noiz_[a-zA-Z0-9_-]{1,128})$")
]
CallVoice = Annotated[str, StringConstraints(pattern=r"^(tuanzi|xiaotian|yunzhou|clone:[a-zA-Z0-9_-]{1,128})$")]
Mode = Literal["companion", "idol", "memorial"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Avatar = Annotated[
    str,
    StringConstraints(
        pattern=r"^([0-5]|data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/]+=*)$",
        max_length=200_000,
    ),
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MessageRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class Message(BaseModel):
    role: MessageRole
    content: str = Field(min_length=1)
    timestamp: datetime = Field(default_factory=utc_now)


class ConversationRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20_000, pattern=r"\S")
    persona_id: Optional[str] = None
    conversation_id: Optional[str] = None
    voice_input: bool = False
    stream: bool = False
    low_latency_audio: bool = False


class ConversationResponse(BaseModel):
    conversation_id: str
    message: str
    audio_url: Optional[str] = None
    audio_error: Optional[str] = None
    remembered: Optional[str] = None
    timestamp: datetime = Field(default_factory=utc_now)


class VoiceRequest(BaseModel):
    _scope: tuple[str, str] | None = PrivateAttr(default=None)
    text: str = Field(min_length=1, max_length=20_000)
    voice_model: str = "default"
    voice_id: Optional[str] = None
    speed: float = Field(default=1.0, ge=0.25, le=4.0)
    pitch: float = Field(default=1.0, ge=0.25, le=4.0)
    volume: float = Field(default=1.0, ge=0.0, le=2.0)
    dialect: Dialect = "mandarin"
    media_type: str = "mp3"


class VoiceResponse(BaseModel):
    audio_url: str
    text: str
    duration: float = Field(ge=0)


class MemoryItem(BaseModel):
    id: str
    text: str
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SystemStatus(BaseModel):
    status: str
    llm_available: bool
    tts_available: bool
    stt_available: bool
    s2s_configured: bool
    memory_available: bool
    auth_required: bool = False
    uptime: float = Field(ge=0)


class LLMProvider(str, Enum):
    DEEPSEEK = "deepseek"
    ZHIPU = "zhipu"


class LLMConfig(BaseModel):
    provider: LLMProvider = LLMProvider.DEEPSEEK
    model: str = "deepseek-flash"
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int = Field(default=1024, ge=1, le=32_768)


class VoiceCloneRequest(BaseModel):
    authorized: StrictBool
    audio_data: str = Field(min_length=1, max_length=12_000_000)
    voice_name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)


class VoiceCloneResponse(BaseModel):
    voice_id: str
    name: str
    description: str = ""
    created_at: str = ""
    status: str = "active"
    provider: str = "noiz"


class VoiceCloneListResponse(BaseModel):
    voices: List[VoiceCloneResponse] = Field(default_factory=list)


class AudioAnalysisResponse(BaseModel):
    duration: float = 0
    sample_rate: int = 0
    channels: int = 0
    file_size_mb: float = 0
    recommended: bool = False
    quality: str = "unknown"
    suggestions: List[str] = Field(default_factory=list)
    error: Optional[str] = None


# ==================== 人格Skill系统 ====================


class PersonaStyleParameters(BaseModel):
    """人格风格参数（0-100）"""

    tone: int = Field(default=50, ge=0, le=100)
    creativity: int = Field(default=50, ge=0, le=100)
    formality: int = Field(default=30, ge=0, le=100)
    humor: int = Field(default=40, ge=0, le=100)
    empathy: int = Field(default=70, ge=0, le=100)


class CompanionSettings(BaseModel):
    mode: Mode = "companion"
    dialect: Dialect = "mandarin"
    voice_id: Optional[VoiceID] = None
    call_voice: CallVoice = "tuanzi"
    auto_memory: bool = True


class NoteRequest(BaseModel):
    text: str = Field(min_length=1, max_length=400, pattern=r"\S")
    kind: Literal["fact", "story", "style"] = "fact"


LearnedStyle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]


class StyleRevision(BaseModel):
    text: LearnedStyle
    at: datetime = Field(default_factory=utc_now)


class GrowthPreview(BaseModel):
    persona_id: str | None = Field(default=None, max_length=128)
    conversation_id: str | None = Field(default=None, min_length=1, max_length=128)
    feedback: str = Field(default="", max_length=2000)
    examples: str = Field(default="", max_length=8000)


class GrowthChange(BaseModel):
    expected_updated_at: datetime
    action: Literal["apply", "undo", "clear"]
    text: LearnedStyle | None = None


class PersonaSkill(CompanionSettings):
    """人格技能"""

    id: str
    name: Name
    avatar: Optional[Avatar] = None
    active_session_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    description: str = Field(default="", max_length=500)
    version: str = "1.0.0"
    growth: list[StyleRevision] = Field(default_factory=list, max_length=8)
    author: str = "user"
    system_prompt: str = Field(default="", max_length=20_000)
    style_parameters: PersonaStyleParameters = Field(default_factory=PersonaStyleParameters)
    custom_instructions: str = Field(default="", max_length=5_000)
    tags: List[str] = Field(default_factory=list)
    is_builtin: bool = False
    is_active: bool = False
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class PersonaCreateRequest(CompanionSettings):
    initial_style: LearnedStyle | None = None
    name: Name
    avatar: Optional[Avatar] = None
    description: str = Field(default="", max_length=500)
    system_prompt: str = Field(default="", max_length=20_000)
    style_parameters: PersonaStyleParameters = Field(default_factory=PersonaStyleParameters)
    custom_instructions: str = Field(default="", max_length=5_000)
    tags: List[str] = Field(default_factory=list)


class PersonaUpdateRequest(BaseModel):
    growth_change: GrowthChange | None = None
    name: Optional[Name] = None
    avatar: Optional[Avatar] = None
    active_session_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    mode: Optional[Mode] = None
    dialect: Optional[Dialect] = None
    voice_id: Optional[VoiceID] = None
    call_voice: Optional[CallVoice] = None
    auto_memory: Optional[bool] = None
    description: Optional[str] = Field(default=None, max_length=500)
    system_prompt: Optional[str] = Field(default=None, max_length=20_000)
    style_parameters: Optional[PersonaStyleParameters] = None
    custom_instructions: Optional[str] = Field(default=None, max_length=5_000)
    tags: Optional[List[str]] = None


class PersonaListResponse(BaseModel):
    personas: List[PersonaSkill] = Field(default_factory=list)


class ActivePersonaResponse(BaseModel):
    persona: PersonaSkill


class PersonaDistillRequest(BaseModel):
    """人格蒸馏请求：从文本描述或对话示例蒸馏人格"""

    source_text: str = Field(min_length=10, max_length=50_000)
    persona_name: str = Field(min_length=1, max_length=100)


class PersonaEvaluation(BaseModel):
    """人格质量评估结果"""

    persona_id: str
    consistency: int = Field(ge=0, le=100)
    naturalness: int = Field(ge=0, le=100)
    distinctiveness: int = Field(ge=0, le=100)
    overall: int = Field(ge=0, le=100)
    comments: str = ""
    sample_replies: List[str] = Field(default_factory=list)
    evaluated_at: datetime = Field(default_factory=utc_now)


class PersonaOptimizeRequest(BaseModel):
    """基于用户反馈学习说话习惯"""

    feedback: Optional[str] = Field(default=None, max_length=2000)


class PersonaHistoryEntry(BaseModel):
    kind: str  # "evaluation" | "optimization"
    summary: str
    data: Dict[str, Any] = Field(default_factory=dict)
    at: datetime = Field(default_factory=utc_now)


class PersonaHistoryResponse(BaseModel):
    persona_id: str
    history: List[PersonaHistoryEntry] = Field(default_factory=list)


# ==================== 多模态 ====================


class VisionChatResponse(BaseModel):
    conversation_id: str
    reply: str
    image_name: Optional[str] = None


class TTSStreamRequest(BaseModel):
    dialect: Dialect = "mandarin"
    """流式TTS请求"""
    text: str = Field(min_length=1, max_length=20_000)
    voice_model: str = "default"
    voice_id: Optional[str] = None
    speed: float = Field(default=1.0, ge=0.25, le=4.0)


# ==================== 跨端同步、语料库、主动问候与备份 ====================


class CorpusImportRequest(BaseModel):
    raw_text: str = Field(min_length=2, max_length=200_000)
    target_speaker: Optional[str] = Field(default=None, max_length=64)
    source: str = Field(default="chat_log", max_length=64)


class ConsolidateRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    limit: int = Field(default=24, ge=2, le=80)


class ReminderCreateRequest(BaseModel):
    persona_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=120, pattern=r"\S")
    message: str = Field(min_length=1, max_length=500, pattern=r"\S")
    due_at: datetime
