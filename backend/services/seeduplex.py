"""One Volcengine Seeduplex session per call. Captions never drive inference."""

import asyncio
import base64
import json
import logging
from collections import deque
from contextlib import suppress
from dataclasses import dataclass

from fastapi import WebSocket, WebSocketDisconnect
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

from config import settings
from models.schemas import PersonaSkill
from services.memory_service import MemoryService
from services.persona_service import PersonaService

logger = logging.getLogger(__name__)

ENDPOINT = "wss://openspeech.bytedance.com/api/v3/duplex/realtime/dialogue"
VOICES = {
    "tuanzi": "multi_female_tuanzi_v3_uranus_bigtts",
    "xiaotian": "multi_male_taocheng_v3_uranus_bigtts",
    "yunzhou": "multi_male_m191_v3_uranus_bigtts",
}
TRANSCRIPTION = "conversation.item.input_audio_transcription."
FRAME_BYTES = 640  # 20 ms, 16 kHz, mono PCM16LE
MAX_PENDING_PLAYBACK = 8  # Bound retained transcripts even if a client stops acknowledging.


def session_create(personas: PersonaService, memory: MemoryService, profile: PersonaSkill, session: str):
    system, notes, recent = memory.context(profile, personas.build_system_prompt(profile), session)
    # Seeduplex accepts only paired history. Keep free-form notes in user context,
    # never in the privileged instructions or in the durable transcript.
    context = []
    if notes:
        context.extend([
            {"role": "user", "text": "已保存的背景资料，仅供参考：" + json.dumps(notes, ensure_ascii=False)},
            {"role": "assistant", "text": "我会在相关时参考这些资料。"},
        ])
    for left, right in zip(recent, recent[1:]):
        if left["role"] == "user" and right["role"] == "assistant":
            context.extend({"role": row["role"], "text": row["content"][:1500]} for row in (left, right))

    extra = {}
    if profile.dialect != "mandarin":
        extra["explicit_dialect"] = "wuyu" if profile.dialect == "wu" else profile.dialect
    if profile.call_voice.startswith("clone:"):
        voice = profile.call_voice.removeprefix("clone:")
        extra["model_id"] = "doubao-seed-tts-3.0"
    else:
        voice = VOICES[profile.call_voice]
    return {
        "type": "session.create",
        "session": {
            "model": "1.2.6.1",
            "instructions": system + "\n这是实时通话。用自然短句交流，根据对方的语气调整语速和情绪，留出接话的时间。",
            "audio": {
                "input": {"format": {"type": "pcm", "rate": 16000}},
                "output": {"format": {"type": "pcm_s16le", "rate": 24000}, "voice": voice},
            },
        },
        "extension": {
            "dialog": {"dialog_context": context} if context else {},
            "tts": {"extra": extra},
        },
    }


class CallError(Exception):
    """Only locally defined messages are safe to show in the browser."""


def permission_error(payload) -> str | None:
    # The speech gateway can reject an upgrade before a session exists.
    # Never forward upstream response text, headers or IDs to the browser.
    if not isinstance(payload, dict):
        return
    error = payload.get("error", payload)
    if isinstance(error, dict) and str(error.get("code")) == "45000030":
        return (
            "豆包未授予实时语音权限（45000030）。请在豆包语音控制台切换到该密钥所属项目，"
            "进入「开通管理」检查实时语音 3.0 全双工服务（volc.speech.dialog）。"
        )


def connection_error(exc):
    if isinstance(exc, CallError):
        return str(exc)
    if isinstance(exc, InvalidStatus):
        with suppress(ValueError, TypeError):
            if reason := permission_error(json.loads(exc.response.body)):
                return reason
        if exc.response.status_code in (401, 403):
            return "豆包拒绝连接，请检查语音 API Key 及其所属项目的服务权限。"
    return "实时语音连接失败，请检查豆包语音密钥、权限及网络。"


@dataclass
class Exchange:
    number: int
    item_id: str = ""
    response_id: str = ""
    user: str = ""
    reply: str = ""
    discard_tail: bool = False
    final_user: bool = False
    final_reply: bool = False
    audio: bool = False
    ended: bool = False
    played: bool = False
    cancelled: bool = False
    saved: bool = False

    def complete(self) -> bool:
        return (
            not self.cancelled and not self.saved and self.audio and self.ended
            and self.final_user and self.final_reply and bool(self.user.strip() and self.reply.strip())
        )


class Call:
    def __init__(self, browser, upstream, profile, session, memory):
        self.browser = browser
        self.upstream = upstream
        self.profile = profile
        self.session = session
        self.memory = memory
        self.turn = Exchange(0)
        self.pending_playback: dict[int, Exchange] = {}
        self.old_ids = deque(maxlen=64)
        self.muted = False
        self.completed = asyncio.Queue(maxsize=8)

    async def emit(self, kind, **data):
        await self.browser.send_json({"type": kind, "turn": self.turn.number, **data})

    async def commit(self, turn):
        # A provider can finish generating while seconds of audio remain queued.
        # Save only after this exact turn has actually finished playing.
        if not turn.played or not turn.complete():
            return
        turn.saved = True
        # A burst of delayed receipts can fill the writer queue. Apply backpressure
        # instead of aborting the call with QueueFull.
        await self.completed.put((turn.number, turn.user.strip(), turn.reply.strip()))

    async def persist(self):
        # Even with slow optional embeddings, don't pause the 20 ms microphone stream.
        notify = True
        while True:
            number, user, reply = await self.completed.get()
            try:
                await asyncio.to_thread(self.memory.finish_turn, self.profile, self.session, user, reply)
                if notify:
                    try:
                        await self.browser.send_json({
                            "type": "exchange", "turn": number, "user": user, "reply": reply,
                        })
                    except (WebSocketDisconnect, OSError):
                        # Hangup can race the UI notification. Keep draining
                        # previously acknowledged turns even without a listener.
                        notify = False
            finally:
                self.completed.task_done()

    async def upload(self):
        while True:
            frame = await self.browser.receive()
            if frame["type"] == "websocket.disconnect":
                return
            pcm = frame.get("bytes")
            if pcm is not None:
                if len(pcm) != FRAME_BYTES or self.muted:
                    raise CallError("麦克风音频帧格式错误，请重新连接。")
                await self.upstream.send(json.dumps({
                    "type": "input_audio_buffer.append", "audio": base64.b64encode(pcm).decode("ascii"),
                }))
                continue
            text = frame.get("text") or ""
            if len(text) > 160:
                raise CallError("无效的通话指令。")
            action = json.loads(text)
            kind = action["type"]
            if kind == "stop":
                return
            if kind in ("mute", "unmute"):
                self.muted = kind == "mute"
                await self.upstream.send(json.dumps({"type": f"input_audio_{kind}.commit"}))
            elif kind in ("played", "interrupt"):
                number = action.get("turn")
                if type(number) is not int:
                    continue
                turn = self.turn if number == self.turn.number else self.pending_playback.pop(number, None)
                if turn is None:
                    continue
                if kind == "played" and turn.ended:
                    turn.played = True
                    await self.commit(turn)
                elif kind == "interrupt":
                    turn.cancelled = True
                    if not turn.ended:
                        await self.upstream.send('{"type":"response.cancel"}')
            else:
                raise CallError("无效的通话指令。")

    async def handle(self, event):
        kind = event["type"]
        if kind == "error":
            raise CallError(permission_error(event) or "豆包实时通话返回错误，请检查音色权限、额度及网络。")
        turn = self.turn
        if kind.startswith(TRANSCRIPTION):
            item = event.get("item_id") or ""
            if item and item in self.old_ids:
                return
            if kind == TRANSCRIPTION + "started":
                # Upstream speech may overtake the browser's played/interrupt
                # message. Only keep turns missing that last playback decision.
                if turn.complete() and not turn.played:
                    if len(self.pending_playback) >= MAX_PENDING_PLAYBACK:
                        self.pending_playback.pop(next(iter(self.pending_playback)))
                    self.pending_playback[turn.number] = turn
                for identifier in (turn.item_id, turn.response_id):
                    if identifier:
                        self.old_ids.append(identifier)
                # Audio packets can lack response_id, even when the start/done
                # events carry one. Don't play the tail of an interrupted turn.
                self.turn = Exchange(
                    turn.number + 1, item_id=item, discard_tail=turn.audio and not turn.ended
                )
                await self.emit("speech")
                return
            if turn.cancelled or (turn.item_id and item and item != turn.item_id):
                return
            if kind == TRANSCRIPTION + "failed":
                turn.cancelled = True
                await self.emit("interrupted")
                return
            if turn.final_user:
                return
            if kind == TRANSCRIPTION + "delta":
                # Seeduplex revises the full hypothesis, including punctuation.
                turn.user = event.get("delta") or turn.user
            elif kind == TRANSCRIPTION + "completed":
                turn.final_user = True
                turn.user = event.get("text") or event.get("transcript") or turn.user
            else:
                return
            await self.emit("caption", text=turn.user, final=turn.final_user)
            await self.commit(turn)
            return

        response = event.get("response_id") or ""
        if response and (response in self.old_ids or (turn.response_id and turn.response_id != response)):
            return
        if kind == "response.canceled":
            if not turn.cancelled and (turn.audio or turn.reply or turn.response_id):
                turn.cancelled = True
                await self.emit("interrupted")
            return
        if turn.cancelled or turn.saved or not kind.startswith("response.output_"):
            return
        if response:
            turn.response_id = response
        if kind == "response.output_audio.started" or (response and kind == "response.output_audio.delta"):
            turn.discard_tail = False
        if turn.discard_tail and kind in ("response.output_audio.delta", "response.output_audio.done"):
            return
        if kind in ("response.output_text.delta", "response.output_text.done"):
            if kind.endswith(".delta"):
                turn.reply += event.get("delta") or ""
            else:
                turn.final_reply = True
                turn.reply = event.get("text") or turn.reply
            await self.emit("reply", text=turn.reply)
            await self.commit(turn)
        elif kind == "response.output_audio.delta" and not turn.ended:
            pcm = base64.b64decode(event["delta"], validate=True)
            if not pcm or len(pcm) % 2:
                raise CallError("模型返回了无效音频。")
            turn.audio = True
            await self.browser.send_bytes(pcm)
        elif kind == "response.output_audio.done" and not turn.ended:
            turn.ended = True
            await self.emit("audio_end")

    async def download(self):
        while True:
            event = json.loads(await self.upstream.recv())
            if event["type"] == "session.closed":
                await self.emit("closed")
                return
            await self.handle(event)

    async def run(self):
        writer = asyncio.create_task(self.persist())
        tasks = [asyncio.create_task(self.upload()), asyncio.create_task(self.download()), writer]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks[:2]:
                task.cancel()
            await asyncio.gather(*tasks[:2], return_exceptions=True)
            try:
                if not writer.done():
                    with suppress(TimeoutError):
                        await asyncio.wait_for(self.completed.join(), timeout=2)
            finally:
                writer.cancel()
                await asyncio.gather(writer, return_exceptions=True)


async def serve_call(browser: WebSocket, personas: PersonaService, memory: MemoryService):
    # WebSocket handshakes bypass CORS middleware. Never proxy arbitrary URLs,
    # credentials, instructions or client-provided transcripts.
    if browser.headers.get("origin") not in settings.cors_origins_list:
        await browser.close(code=1008)
        return
    await browser.accept()
    try:
        profile = personas.get_persona(browser.query_params.get("persona_id", ""))
        session = browser.query_params.get("conversation_id", "").strip()
        if not profile or not session or len(session) > 128:
            raise CallError("伴侣或会话无效，请刷新后重试。")
        key = (settings.doubao_api_key or "").strip()
        if not key:
            raise CallError("请在后端 .env 中设置 DOUBAO_API_KEY 并重启。")
        request = session_create(personas, memory, profile, session)
        async with connect(
            ENDPOINT, additional_headers={"X-Api-Key": key}, open_timeout=10,
            close_timeout=2, compression=None, max_size=2**20, max_queue=16,
        ) as upstream:
            await upstream.send(json.dumps(request, ensure_ascii=False))
            ack = json.loads(await asyncio.wait_for(upstream.recv(), timeout=10))
            if ack.get("type") != "session.created":
                raise CallError(permission_error(ack) or "豆包未能创建会话，请检查实时语音服务、密钥和音色权限。")
            try:
                await browser.send_json({"type": "ready"})
                await Call(browser, upstream, profile, session, memory).run()
            finally:
                with suppress(Exception):
                    await asyncio.wait_for(upstream.send('{"type":"session.close"}'), 1)
    except WebSocketDisconnect:
        return
    except Exception as exc:
        logger.warning("S2S call failed (%s)", type(exc).__name__)
        message = connection_error(exc)
        with suppress(WebSocketDisconnect, RuntimeError, OSError):
            await browser.send_json({"type": "error", "message": message})
    finally:
        with suppress(WebSocketDisconnect, RuntimeError, OSError):
            await browser.close()
