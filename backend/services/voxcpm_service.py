import os
import json
import time
import uuid
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

try:
    from voxcpm import VoxCPM  # type: ignore

    VOXCPM_AVAILABLE = True
except ImportError:
    VoxCPM = None
    VOXCPM_AVAILABLE = False
    logger.info("voxcpm 未安装，本地音色克隆不可用（将回退到云端克隆/TTS链路）")

VOXCPM_DIR = Path("./voice_clones/voxcpm")
MODEL_ID = os.getenv("VOXCPM_MODEL_ID", "openbmb/VoxCPM-0.5B")


class VoxCPMService:
    """VoxCPM 本地音色克隆服务（zero-shot，设计为在 GPU 机器上开箱即用）。

    部署（有显卡/Apple Silicon 的机器）：
        pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121  # 按CUDA版本选择
        pip install voxcpm
        首次合成时自动从 HuggingFace 下载模型（约1GB），无需手动管理权重。

    环境变量：
        VOXCPM_MODEL_ID            默认 openbmb/VoxCPM-0.5B
        VOXCPM_INFERENCE_TIMESTEPS 推理步数，默认10（越小越快，质量略降）
        VOXCPM_CFG_VALUE           引导强度，默认2.0
        VOXCPM_MAX_TEXT_CHARS      单次合成文本上限，默认400

    克隆原理：zero-shot voice cloning —— 合成时同时传入参考音频与它的文字转写。
    转写在创建克隆时自动用 MiMo ASR 提取（也可手动指定），
    因此本机无需任何"训练"步骤，保存参考音频即完成克隆。
    """

    def __init__(self, base_dir: Path = VOXCPM_DIR):
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.base_dir / "clones.json"
        self._model: Optional[object] = None
        self._model_load_error: Optional[str] = None

        self.inference_timesteps = int(os.getenv("VOXCPM_INFERENCE_TIMESTEPS", "10"))
        self.cfg_value = float(os.getenv("VOXCPM_CFG_VALUE", "2.0"))
        self.max_text_chars = int(os.getenv("VOXCPM_MAX_TEXT_CHARS", "400"))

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
                "voxcpm 未安装。请在有显卡的机器上执行: "
                "pip install torch torchaudio && pip install voxcpm"
            )
        if self._model_load_error:
            raise RuntimeError(f"VoxCPM模型此前加载失败: {self._model_load_error}")

        t0 = time.time()
        logger.info(f"加载VoxCPM模型 {MODEL_ID} ...")
        try:
            # 官方接口：from_pretrained 内部处理权重下载与设备放置
            self._model = VoxCPM.from_pretrained(MODEL_ID)
        except Exception as e:
            self._model_load_error = str(e)
            raise RuntimeError(f"VoxCPM模型加载失败（首次运行会从HuggingFace下载约1GB）: {e}") from e

        dev = self.gpu_info()
        device_hint = (
            f"cuda({dev['cuda_name']})" if dev["cuda_available"] else ("mps" if dev["mps_available"] else "cpu")
        )
        logger.info(f"VoxCPM模型加载完成（{time.time() - t0:.1f}s，设备提示: {device_hint}）")
        return self._model

    # ---------- 注册表 ----------

    def _load_registry(self) -> dict:
        if self.registry_path.exists():
            try:
                return json.loads(self.registry_path.read_text(encoding="utf-8"))
            except Exception as e:
                logger.error(f"读取克隆注册表失败: {e}")
        return {"clones": {}}

    def _save_registry(self, data: dict):
        self.registry_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 克隆管理 ----------

    async def create_clone(
        self,
        audio_data: bytes,
        voice_name: str,
        description: str = "",
        transcript: Optional[str] = None,
    ) -> dict:
        """保存参考音频并创建可用克隆。

        transcript：参考音频的文字内容。不传则自动用 MiMo ASR 提取；
        均不可得时留空并在日志警告（克隆相似度会下降）。
        """
        clone_id = uuid.uuid4().hex[:12]
        audio_path = self.base_dir / f"{clone_id}.wav"

        from services.voice_service import VoiceService

        wav_data = await VoiceService._convert_to_wav(audio_data)

        duration_err = None
        used_asr = False
        if not transcript or not transcript.strip():
            transcript_final = ""
            try:
                from services.mimo_voice_service import MimoVoiceService

                mimo = MimoVoiceService()
                if mimo.available:
                    got = await mimo.recognize(wav_data)
                    if got and got.strip():
                        transcript_final = got.strip()
                        used_asr = True
            except Exception as e:
                duration_err = str(e)
                logger.warning(f"自动提取转写失败: {e}")
            if not transcript_final:
                logger.warning(
                    "参考音频缺少文字转写（transcript 为空）。"
                    "VoxCPM zero-shot 克隆依赖转写文本，缺失会显著降低音色相似度。"
                    "可通过 PUT 补充或在安静环境重新录制。"
                )
            transcript = transcript_final
        else:
            transcript = transcript.strip()

        audio_path.write_bytes(wav_data)

        entry = {
            "clone_id": clone_id,
            "name": voice_name,
            "description": description,
            "audio_file": str(audio_path),
            "transcript": transcript,
            "transcript_source": "manual" if used_asr is False and transcript else ("asr" if used_asr else "none"),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "status": "ready",
        }
        if duration_err:
            entry["asr_error"] = duration_err

        registry = self._load_registry()
        registry["clones"][clone_id] = entry
        self._save_registry(registry)

        logger.info(f"创建VoxCPM克隆音色: {voice_name} ({clone_id}) 转写来源={entry['transcript_source']}")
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
        path = Path(entry.get("audio_file", ""))
        if path.exists():
            try:
                path.unlink()
            except Exception as e:
                logger.warning(f"删除参考音频失败: {e}")
        self._save_registry(registry)
        return True

    # ---------- 合成 ----------

    async def synthesize_with_clone(self, text: str, clone_id: str, speed: float = 1.0) -> bytes:
        """用克隆音色合成语音，返回 WAV 字节流。"""
        clone = self.get_clone(clone_id)
        if clone is None:
            raise ValueError(f"VoxCPM克隆不存在: {clone_id}")

        ref_path = Path(clone["audio_file"])
        if not ref_path.exists():
            raise FileNotFoundError(f"参考音频丢失: {ref_path}")

        text = text.strip()[: self.max_text_chars]
        prompt_text = (clone.get("transcript") or "").strip()

        model = self._load_model()  # 未安装/加载失败 → 抛 RuntimeError，调用方降级
        import io
        import torchaudio  # type: ignore

        logger.info(
            f"VoxCPM合成({clone['name']}): {text[:30]}... "
            f"[timesteps={self.inference_timesteps} cfg={self.cfg_value} 有转写={bool(prompt_text)}]"
        )

        out_path = self.base_dir / f"out_{uuid.uuid4().hex[:8]}.wav"
        try:
            result = model.generate(
                text=text,
                prompt_wav_path=str(ref_path),
                prompt_text=prompt_text,
                output_path=str(out_path),
                cfg_value=self.cfg_value,
                inference_timesteps=self.inference_timesteps,
            )
            if out_path.exists():
                wav, sr = torchaudio.load(str(out_path))
            elif result is not None:
                # 兼容返回张量列表的版本
                import torch  # type: ignore

                tensor = result[-1] if isinstance(result, (list, tuple)) else result
                if isinstance(tensor, list):
                    tensor = tensor[-1]
                if hasattr(tensor, "cpu"):
                    tensor = tensor.cpu()
                wav = tensor if tensor.dim() == 2 else tensor.unsqueeze(0)
                sr = getattr(model, "sample_rate", 16000)
                buf = io.BytesIO()
                torchaudio.save(buf, wav.float(), int(sr), format="wav")
                return buf.getvalue()
            else:
                raise RuntimeError("VoxCPM未返回音频数据")

            buf = io.BytesIO()
            torchaudio.save(buf, wav, int(sr), format="wav")
            return buf.getvalue()
        finally:
            if out_path.exists():
                try:
                    out_path.unlink()
                except Exception:
                    pass
