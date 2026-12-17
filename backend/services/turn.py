"""Snapshot the selected persona once for the entire exchange."""

from dataclasses import dataclass

from fastapi import HTTPException

from models.schemas import Message, PersonaSkill, VoiceRequest
from services.memory_service import MemoryService
from services.persona_service import PersonaService


def resolve_persona(service: PersonaService, persona_id: str | None) -> PersonaSkill:
    profile = service.get_persona(persona_id) if persona_id is not None else service.get_active_persona()
    if not profile:
        raise HTTPException(status_code=404, detail="伴侣不存在，请重新选择")
    return profile


@dataclass
class Turn:
    persona: PersonaSkill
    session: str
    messages: list[Message]
    memory_count: int

    @classmethod
    def begin(cls, personas: PersonaService, memory: MemoryService, persona_id, session, user):
        persona = resolve_persona(personas, persona_id)
        messages, count = memory.build_messages(persona, personas.build_system_prompt(persona), session, user)
        return cls(persona, session, messages, count)

    def voice(self, text: str):
        request = VoiceRequest(text=text, dialect=self.persona.dialect, voice_id=self.persona.voice_id)
        request._scope = (self.persona.id, self.session)
        return request

    def finish(self, memory: MemoryService, reply: str):
        return memory.finish_turn(self.persona, self.session, self.messages[-1].content, reply)
