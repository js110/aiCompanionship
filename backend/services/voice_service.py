import httpx
import base64
import json
import time
import hashlib
import aiofiles
import os
from typing import Optional, Tuple
from models.schemas import VoiceRequest, VoiceResponse
from config import settings
from services.mimo_voice_service import MimoVoiceService
import logging
from pydub import AudioSegment
import io

logger = logging.getLogger(__name__)

AUDIO_CACHE_DIR = "./audio_cache"


class VoiceService:
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        self.audio_cache_dir = AUDIO_CACHE_DIR
        os.makedirs(self.audio_cache_dir, exist_ok=True)
        self.mimo_voice_service = MimoVoiceService()
        
        # 初始化Noiz.ai声音克隆服务
        self.noiz_voice_clone_service = None
        
        try:
            from services.noiz_voice_clone_service import NoizVoiceCloneService
            self.noiz_voice_clone_service = NoizVoiceCloneService()
            logger.info("Noiz.ai声音克隆服务初始化成功")
        except ImportError as e:
            logger.warning(f"Noiz.ai声音克隆服务初始化失败: {e}")
        
    async def text_to_speech(self, request: VoiceRequest) -> VoiceResponse:
        """文本转语音 - 克隆声音(VoxCPM/Noiz.ai)优先，备用MiMo TTS"""
        logger.info(f"开始文本转语音: {request.text[:50]}...")

        # VoxCPM本地克隆音色（需GPU，未安装时自动降级）
        if request.voice_id and request.voice_id.startswith("voxcpm_"):
            logger.info(f"使用VoxCPM克隆声音: {request.voice_id}")
            try:
                from services.voxcpm_service import VoxCPMService

                vcpm = VoxCPMService()
                clone_id = request.voice_id.replace("voxcpm_", "")
                audio_data = await vcpm.synthesize_with_clone(
                    request.text, clone_id, speed=request.speed
                )
                cache_key = f"vx_{hashlib.md5((request.voice_id + request.text).encode()).hexdigest()[:16]}"
                cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.wav")
                async with aiofiles.open(cached_file, "wb") as f:
                    await f.write(audio_data)
                return VoiceResponse(
                    audio_url=f"/audio/{cache_key}.wav",
                    text=request.text,
                    duration=await self._get_audio_duration(audio_data),
                )
            except Exception as e:
                logger.warning(f"VoxCPM合成失败，降级到其他TTS: {e}")

        # 检查是否使用Noiz.ai克隆声音
        if request.voice_id and (request.voice_id.startswith("noiz_") or request.voice_id == "1eaaae08"):
            logger.info(f"使用Noiz.ai克隆声音: {request.voice_id}")
            return await self._text_to_speech_with_noiz_clone(request)
        
        # MiMo TTS
        cache_key = self._generate_cache_key(request)
        if self.mimo_voice_service.available:
            mimo_cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.wav")
            try:
                if os.path.exists(mimo_cached_file):
                    logger.info(f"使用 MiMo 缓存文件: {mimo_cached_file}")
                    async with aiofiles.open(mimo_cached_file, "rb") as file:
                        audio_data = await file.read()
                else:
                    logger.info("使用 MiMo-V2.5-TTS 生成语音")
                    audio_data = await self.mimo_voice_service.synthesize(request.text)
                    async with aiofiles.open(mimo_cached_file, "wb") as file:
                        await file.write(audio_data)

                return VoiceResponse(
                    audio_url=f"/audio/{cache_key}.wav",
                    text=request.text,
                    duration=await self._get_audio_duration(audio_data),
                )
            except Exception as error:
                logger.error("MiMo语音合成失败，尝试备用服务: %s", error)

        # 备用：Noiz.ai TTS
        noiz_api_key = os.getenv("NOIZ_API_KEY")
        if noiz_api_key and noiz_api_key != "your_noiz_api_key_here":
            logger.info("尝试Noiz.ai TTS")
            try:
                audio_data = await self._call_noiz_tts(request)
                if audio_data:
                    cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.mp3")
                    async with aiofiles.open(cached_file, 'wb') as f:
                        await f.write(audio_data)
                    
                    return VoiceResponse(
                        audio_url=f"/audio/{cache_key}.mp3",
                        text=request.text,
                        duration=await self._get_audio_duration(audio_data)
                    )
            except Exception as e:
                logger.error(f"Noiz.ai TTS处理失败: {type(e).__name__}: {e}")
        
        # 最后使用本地TTS（gTTS）
        logger.info("使用本地TTS（gTTS）")
        try:
            audio_data = await self._local_tts(request)
            cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.mp3")
            async with aiofiles.open(cached_file, 'wb') as f:
                await f.write(audio_data)
            
            return VoiceResponse(
                audio_url=f"/audio/{cache_key}.mp3",
                text=request.text,
                duration=await self._get_audio_duration(audio_data)
            )
            
        except Exception as e:
            logger.error(f"本地TTS处理失败: {type(e).__name__}: {e}")
            silent_audio = AudioSegment.silent(duration=2000)
            buffer = io.BytesIO()
            silent_audio.export(buffer, format="mp3")
            audio_data = buffer.getvalue()
            
            cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.mp3")
            async with aiofiles.open(cached_file, 'wb') as f:
                await f.write(audio_data)
            
            return VoiceResponse(
                audio_url=f"/audio/{cache_key}.mp3",
                text=request.text,
                duration=2.0
            )
    
    async def speech_to_text(self, audio_data: bytes) -> str:
        """语音转文本 - 优先使用MiMo，备用Noiz.ai"""
        logger.info(f"语音转文本，音频大小: {len(audio_data)} bytes")

        # 优先使用 MiMo-V2.5-ASR
        if self.mimo_voice_service.available:
            try:
                wav_audio = await self._convert_to_wav(audio_data)
                result = await self.mimo_voice_service.recognize(wav_audio)
                if result:
                    return result
            except Exception as error:
                logger.error("MiMo语音识别失败: %s", error)
        
        # 备用：Noiz.ai语音识别
        noiz_api_key = os.getenv("NOIZ_API_KEY")
        if noiz_api_key and noiz_api_key != "your_noiz_api_key_here":
            logger.info("尝试Noiz.ai语音识别")
            try:
                result = await self._call_noiz_stt(audio_data)
                if result and result.strip():
                    return result
            except Exception as e:
                logger.error(f"Noiz.ai语音识别失败: {e}")
        
        # 最后使用模拟语音识别
        logger.info("使用模拟语音识别")
        return await self._local_stt(audio_data)
    
    async def _call_noiz_tts(self, request: VoiceRequest) -> bytes:
        """调用Noiz.ai语音合成API"""
        logger.info(f"调用Noiz.ai TTS API，文本长度: {len(request.text)}")
        
        noiz_api_key = os.getenv("NOIZ_API_KEY")
        noiz_api_base_url = os.getenv("NOIZ_API_BASE_URL", "https://api.noiz.ai/v1")
        
        if not noiz_api_key or noiz_api_key == "your_noiz_api_key_here":
            raise ValueError("Noiz.ai API密钥未配置")
        
        try:
            endpoints_to_try = [
                f"{noiz_api_base_url}/synthesize",
                f"{noiz_api_base_url}/tts",
                f"{noiz_api_base_url}/text-to-speech"
            ]
            
            headers = {
                "Authorization": f"Bearer {noiz_api_key}",
                "Content-Type": "application/json",
                "Accept": "audio/mpeg"
            }
            
            payload = {
                "text": request.text[:1000],
                "voice": request.voice_model if request.voice_model != "default" else "default",
                "speed": request.speed,
                "pitch": request.pitch,
                "format": "mp3",
                "sample_rate": 16000
            }
            
            for endpoint in endpoints_to_try:
                try:
                    response = await self.client.post(
                        endpoint,
                        headers=headers,
                        json=payload,
                        timeout=30.0
                    )
                    
                    if response.status_code == 200:
                        content_type = response.headers.get("content-type", "")
                        if "audio/" in content_type or "application/octet-stream" in content_type:
                            return response.content
                    
                except Exception as e:
                    logger.error(f"Noiz.ai TTS端点 {endpoint} 调用失败: {e}")
                    continue
            
            # 降级到gTTS
            return await self._local_tts(request)
                
        except Exception as e:
            logger.error(f"Noiz.ai TTS API调用失败: {type(e).__name__}: {e}")
            return await self._local_tts(request)
    
    async def _local_tts(self, request: VoiceRequest) -> bytes:
        """本地TTS（gTTS）"""
        from gtts import gTTS
        import tempfile
        
        try:
            tts = gTTS(text=request.text, lang='zh-cn')
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as f:
                tts.save(f.name)
                with open(f.name, 'rb') as audio_file:
                    audio_data = audio_file.read()
            os.unlink(f.name)
            return audio_data
        except:
            silent_audio = AudioSegment.silent(duration=1000)
            buffer = io.BytesIO()
            silent_audio.export(buffer, format="mp3")
            return buffer.getvalue()
    
    @staticmethod
    async def _convert_to_wav(audio_data: bytes) -> bytes:
        """将音频转换为WAV格式"""
        try:
            detected_format = None
            if len(audio_data) >= 4:
                if audio_data[:4] == b'RIFF' and len(audio_data) > 8 and audio_data[8:12] == b'WAVE':
                    detected_format = 'wav'
                elif audio_data[:4] == b'\x1a\x45\xdf\xa3':
                    detected_format = 'webm'
                elif audio_data[:4] == b'ID3' or (audio_data[0] == 0xff and (audio_data[1] & 0xe0) == 0xe0):
                    detected_format = 'mp3'
                elif audio_data[:4] == b'OggS':
                    detected_format = 'ogg'
            
            formats_to_try = []
            if detected_format:
                formats_to_try.append(detected_format)
            
            for fmt in ['webm', 'ogg', 'mp4', 'mp3', 'wav']:
                if fmt not in formats_to_try:
                    formats_to_try.append(fmt)
            
            for fmt in formats_to_try:
                try:
                    audio = AudioSegment.from_file(io.BytesIO(audio_data), format=fmt)
                    
                    if audio.sample_width != 2:
                        audio = audio.set_sample_width(2)
                    
                    audio = audio.set_channels(1)
                    audio = audio.set_frame_rate(16000)
                    
                    buffer = io.BytesIO()
                    audio.export(buffer, format="wav", parameters=[
                        "-ac", "1",
                        "-ar", "16000",
                        "-sample_fmt", "s16"
                    ])
                    
                    return buffer.getvalue()
                    
                except Exception as e:
                    logger.debug(f"无法以{fmt}格式加载音频: {e}")
                    continue
            
            return audio_data
            
        except Exception as e:
            logger.error(f"音频格式转换失败: {e}")
            return audio_data
    
    async def _local_stt(self, audio_data: bytes) -> str:
        """本地STT（模拟）"""
        return "这是模拟的语音识别结果。请配置语音API以使用完整功能。"
    
    async def _call_noiz_stt(self, audio_data: bytes) -> str:
        """调用Noiz.ai语音识别API"""
        logger.info(f"调用Noiz.ai语音识别API，音频大小: {len(audio_data)} bytes")
        
        noiz_api_key = os.getenv("NOIZ_API_KEY")
        noiz_api_base_url = os.getenv("NOIZ_API_BASE_URL", "https://api.noiz.ai/v1")
        
        if not noiz_api_key or noiz_api_key == "your_noiz_api_key_here":
            raise ValueError("Noiz.ai API密钥未配置")
        
        try:
            endpoints_to_try = [
                f"{noiz_api_base_url}/recognize",
                f"{noiz_api_base_url}/stt",
                f"{noiz_api_base_url}/speech-to-text"
            ]
            
            headers = {
                "Authorization": f"Bearer {noiz_api_key}",
                "Content-Type": "audio/wav",
                "Accept": "application/json"
            }
            
            wav_audio = await self._convert_to_wav(audio_data)
            
            for endpoint in endpoints_to_try:
                try:
                    response = await self.client.post(
                        endpoint,
                        headers=headers,
                        content=wav_audio,
                        timeout=30.0
                    )
                    
                    if response.status_code == 200:
                        try:
                            result_data = response.json()
                            
                            text = None
                            if isinstance(result_data, dict):
                                for field in ["text", "transcript", "result", "content"]:
                                    if field in result_data:
                                        text = result_data[field]
                                        break
                            elif isinstance(result_data, str):
                                text = result_data
                            
                            if text and text.strip():
                                return text
                        except Exception:
                            text = response.text.strip()
                            if text:
                                return text
                    
                except Exception as e:
                    logger.error(f"Noiz.ai STT端点 {endpoint} 调用失败: {e}")
                    continue
            
            return await self._local_stt(audio_data)
                
        except Exception as e:
            logger.error(f"Noiz.ai STT API调用失败: {type(e).__name__}: {e}")
            return await self._local_stt(audio_data)
    
    async def _text_to_speech_with_noiz_clone(self, request: VoiceRequest) -> VoiceResponse:
        """使用Noiz.ai克隆声音进行文本转语音"""
        logger.info(f"使用Noiz.ai克隆声音进行TTS: voice_id={request.voice_id}")
        
        try:
            from services.noiz_voice_clone_service import NoizVoiceCloneService
        except ImportError:
            logger.error("NoizVoiceCloneService未找到")
            request.voice_id = None
            return await self.text_to_speech(request)
        
        noiz_clone_service = NoizVoiceCloneService()
        
        try:
            audio_data = await noiz_clone_service.synthesize_with_cloned_voice(
                text=request.text,
                voice_id=request.voice_id,
                speed=request.speed,
                pitch=request.pitch
            )
            
            if not audio_data:
                logger.error("Noiz.ai克隆声音合成失败")
                request.voice_id = None
                return await self.text_to_speech(request)
            
            cache_key = self._generate_cache_key(request)
            cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.mp3")
            
            async with aiofiles.open(cached_file, 'wb') as f:
                await f.write(audio_data)
            
            return VoiceResponse(
                audio_url=f"/audio/{cache_key}.mp3",
                text=request.text,
                duration=await self._get_audio_duration(audio_data)
            )
            
        except Exception as e:
            logger.error(f"Noiz.ai克隆声音TTS失败: {type(e).__name__}: {e}")
            request.voice_id = None
            return await self.text_to_speech(request)
            
        finally:
            await noiz_clone_service.close()
    
    def _generate_cache_key(self, request: VoiceRequest) -> str:
        """生成缓存键"""
        text_hash = hashlib.md5(request.text.encode()).hexdigest()[:16]
        voice_info = f"{request.voice_model}_{request.speed}_{request.pitch}"
        voice_hash = hashlib.md5(voice_info.encode()).hexdigest()[:8]
        return f"tts_{text_hash}_{voice_hash}"
    
    async def _get_audio_duration(self, audio_data: bytes) -> float:
        """获取音频时长"""
        try:
            audio = AudioSegment.from_file(io.BytesIO(audio_data))
            return len(audio) / 1000.0
        except:
            return 0.0
    
    async def close(self):
        """关闭HTTP客户端"""
        await self.client.aclose()
        if self.noiz_voice_clone_service:
            await self.noiz_voice_clone_service.close()
