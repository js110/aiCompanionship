import asyncio
import io
import json
import logging
import os
import threading
import time
import uuid
import wave
from functools import lru_cache
from pathlib import Path
from typing import Optional

from config import settings
from services.dialects import DIALECTS, Dialect

logger = logging.getLogger(__name__)

try:
    from voxcpm import VoxCPM  # type: ignore

    VOXCPM_AVAILABLE = True
except (ImportError, OSError, RuntimeError):
    VoxCPM = None
    VOXCPM_AVAILABLE = False
    logger.info("voxcpm 未安装，本地音色克隆不可用")

VOXCPM_DIR = Path("./voice_clones/voxcpm")
MODEL_ID = settings.voxcpm_model_id


class VoxCPMService:
    """Local reference storage. No sample is sent to ASR or another provider."""

    def __init__(self, base_dir: Path = VOXCPM_DIR):
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.base_dir / "clones.json"
        self._model: Optional[object] = None
        self._inference_lock = threading.Lock()

        self.inference_timesteps = int(os.getenv("VOXCPM_INFERENCE_TIMESTEPS", "10"))
        self.cfg_value = float(os.getenv("VOXCPM_CFG_VALUE", "2.0"))
        self.max_text_chars = max(1, int(os.getenv("VOXCPM_MAX_TEXT_CHARS", "400")))

    @property
    def available(self) -> bool:
        return VOXCPM_AVAILABLE

    def gpu_info(self) -> dict:
        """GPU/设备诊断信息（供状态端点展示）"""
        info = {"torch_installed": False, "cuda_available": False, "cuda_name": None, "mps_available": False}
        try:
            import torch  # type: ignore

            info["torch_installed"] = True
            info["cuda_available"] = bool(torch.cuda.is_available())
            if torch.cuda.is_available():
                info["cuda_name"] = torch.cuda.get_device_name(0)
            info["mps_available"] = bool(
                getattr(torch.backends, "mps", None) and torch.backends.mps.is_available()
            )
        except ImportError:
            pass
        except Exception as e:  # pragma: no cover - 防御性
            logger.debug(f"读取GPU信息失败: {e}")
        return info

    # ---------- 模型 ----------

    def _load_model(self):
        if self._model is not None:
            return self._model
        if not VOXCPM_AVAILABLE:
            raise RuntimeError(
                "voxcpm 未安装。请在有显卡的机器上执行: pip install torch torchaudio && pip install voxcpm"
            )

        t0 = time.time()
        logger.info(f"加载VoxCPM模型 {MODEL_ID} ...")
        try:
            # 官方接口：from_pretrained 内部处理权重下载与设备放置
            self._model = VoxCPM.from_pretrained(MODEL_ID, load_denoiser=False)
        except Exception as e:
            raise RuntimeError(f"VoxCPM模型加载失败: {e}") from e

        dev = self.gpu_info()
        device_hint = (
            f"cuda({dev['cuda_name']})"
            if dev["cuda_available"]
            else ("mps" if dev["mps_available"] else "cpu")
        )
        logger.info(f"VoxCPM模型加载完成（{time.time() - t0:.1f}s，设备提示: {device_hint}）")
        return self._model

    # ---------- 注册表 ----------

    def _load_registry(self) -> dict:
        if self.registry_path.exists():
            try:
                return json.loads(self.registry_path.read_text(encoding="utf-8"))
            except Exception as e:
                raise RuntimeError("无法读取音色库，请先恢复备份") from e
        return {"clones": {}}

    def _save_registry(self, data: dict):
        tmp = self.registry_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.registry_path)

    # ---------- 克隆管理 ----------

    async def create_clone(
        self,
        audio_data: bytes,
        voice_name: str,
        description: str = "",
        transcript: Optional[str] = None,
    ) -> dict:
        """Decode a bounded mono sample without making cloud requests."""
        from services.voice_service import decode_audio

        wav_data = await decode_audio(audio_data, limit=30, min_seconds=3)
        clone_id = uuid.uuid4().hex[:12]
        audio_path = self.base_dir / f"{clone_id}.wav"
        transcript = (transcript or "").strip()
        entry = {
            "clone_id": clone_id,
            "name": voice_name,
            "description": description,
            "audio_file": str(audio_path),
            "transcript": transcript,
            "transcript_source": "manual" if transcript else "none",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "status": "registered",
            "authorized": True,
        }
        registry = self._load_registry()
        registry["clones"][clone_id] = entry
        audio_path.write_bytes(wav_data)
        try:
            self._save_registry(registry)
        except Exception:
            audio_path.unlink(missing_ok=True)
            raise
        return entry

    def update_transcript(self, clone_id: str, transcript: str) -> Optional[dict]:
        registry = self._load_registry()
        entry = registry["clones"].get(clone_id)
        if entry is None:
            return None
        entry["transcript"] = transcript.strip()
        entry["transcript_source"] = "manual"
        self._save_registry(registry)
        return entry

    def list_clones(self) -> list:
        registry = self._load_registry()
        entries = []
        for e in registry["clones"].values():
            e = dict(e)
            path = Path(e.get("audio_file", ""))
            e["audio_exists"] = path.exists()
            entries.append(e)
        return sorted(entries, key=lambda x: x.get("created_at", ""), reverse=True)

    def get_clone(self, clone_id: str) -> Optional[dict]:
        return self._load_registry()["clones"].get(clone_id)

    def delete_clone(self, clone_id: str) -> bool:
        registry = self._load_registry()
        entry = registry["clones"].pop(clone_id, None)
        if entry is None:
            return False
        Path(entry["audio_file"]).unlink(missing_ok=True)
        self._save_registry(registry)
        return True

    async def synthesize_with_clone(
        self,
        text: str,
        clone_id: str | None,
        speed: float = 1.0,
        dialect: Dialect = "mandarin",
    ) -> bytes:
        # Keep inference off the ASGI loop. A lock in the worker also survives caller cancellation.
        return await asyncio.to_thread(self._generate, text, clone_id, speed, dialect)

    def _generate(self, text, clone_id, speed, dialect) -> bytes:
        import numpy as np

        with self._inference_lock:
            clone = self.get_clone(clone_id) if clone_id else None
            if clone_id and (not clone or not clone.get("authorized")):
                raise ValueError("请重新确认授权并导入音色")
            if clone and not Path(clone["audio_file"]).is_file():
                raise FileNotFoundError("参考音频已删除")
            model = self._load_model()
            v2 = type(model.tts_model).__name__ == "VoxCPM2Model"
            params = dict(cfg_value=self.cfg_value, inference_timesteps=self.inference_timesteps)
            transcript = (clone or {}).get("transcript", "")
            if v2 and clone:
                params["reference_wav_path"] = clone["audio_file"]
            # Continuation and instruction control are mutually exclusive in the upstream CLI.
            if transcript and dialect == "mandarin" and speed == 1:
                params.update(prompt_wav_path=clone["audio_file"], prompt_text=transcript)
                prefix = ""
            elif v2:
                rate = "慢一点" if speed < 1 else "快一点" if speed > 1 else "自然语速"
                prefix = f"(用{DIALECTS[dialect][0]}，{rate}，温和亲切)"
            else:
                raise ValueError("旧模型仅支持带转写的普通话续读，请改用 VoxCPM2")

            text = text.strip()
            if not text or len(text) > 4000:
                raise ValueError("请提供 1–4000 字文本")
            buf = io.BytesIO()
            with wave.open(buf, "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(int(model.tts_model.sample_rate))
                for start in range(0, len(text), self.max_text_chars):
                    part = text[start : start + self.max_text_chars]
                    samples = np.asarray(model.generate(text=prefix + part, **params)).reshape(-1)
                    if not samples.size or not np.isfinite(samples).all() or not np.any(samples):
                        raise RuntimeError("模型未生成有效音频")
                    out.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
            return buf.getvalue()


@lru_cache(maxsize=1)
def get_voxcpm_service() -> VoxCPMService:
    return VoxCPMService()
