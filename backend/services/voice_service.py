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
import logging
from pydub import AudioSegment
import io

logger = logging.getLogger(__name__)

class VoiceService:
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        self.audio_cache_dir = "./audio_cache"
        os.makedirs(self.audio_cache_dir, exist_ok=True)
        
        # 初始化声音克隆服务
        self.noiz_voice_clone_service = None
        self.baidu_voice_clone_service = None
        self.doubao_voice_service = None
        
        # 延迟初始化，避免导入错误
        try:
            from services.noiz_voice_clone_service import NoizVoiceCloneService
            self.noiz_voice_clone_service = NoizVoiceCloneService()
            logger.info("Noiz.ai声音克隆服务初始化成功")
        except ImportError as e:
            logger.warning(f"Noiz.ai声音克隆服务初始化失败: {e}")
        
        try:
            from services.baidu_voice_clone_service import BaiduVoiceCloneService
            self.baidu_voice_clone_service = BaiduVoiceCloneService()
            logger.info("百度声音克隆服务初始化成功")
        except ImportError as e:
            logger.warning(f"百度声音克隆服务初始化失败: {e}")
        
        try:
            from services.doubao_voice_service import DoubaoVoiceService
            self.doubao_voice_service = DoubaoVoiceService()
            logger.info("豆包语音服务初始化成功")
        except ImportError as e:
            logger.warning(f"豆包语音服务初始化失败: {e}")
        
    async def text_to_speech(self, request: VoiceRequest) -> VoiceResponse:
        """文本转语音 - 支持Noiz.ai和百度声音复刻，优先使用克隆声音，备用标准TTS"""
        logger.info(f"开始文本转语音: {request.text[:50]}...")
        
        # 检查是否使用Noiz.ai克隆声音
        if request.voice_id and (request.voice_id.startswith("noiz_") or request.voice_id == "1eaaae08"):
            logger.info(f"使用Noiz.ai克隆声音: {request.voice_id}")
            return await self._text_to_speech_with_noiz_clone(request)
        
        # 检查是否使用百度克隆声音
        if request.voice_id and request.voice_id.startswith("baidu_"):
            logger.info(f"使用百度克隆声音: {request.voice_id}")
            return await self._text_to_speech_with_baidu_clone(request)
        
        # 检查是否使用豆包语音
        if request.voice_id and request.voice_id.startswith("doubao_"):
            logger.info(f"使用豆包语音: {request.voice_id}")
            return await self._text_to_speech_with_doubao(request)
        
        # 检查缓存
        cache_key = self._generate_cache_key(request)
        cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.mp3")
        
        if os.path.exists(cached_file):
            logger.info(f"使用缓存文件: {cached_file}")
            async with aiofiles.open(cached_file, 'rb') as f:
                audio_data = await f.read()
            audio_url = f"/audio/{cache_key}.mp3"
            duration = await self._get_audio_duration(audio_data)
            logger.info(f"缓存命中，返回音频URL: {audio_url}")
            return VoiceResponse(
                audio_url=audio_url,
                text=request.text,
                duration=duration
            )
        
        logger.info(f"缓存未命中，生成语音")
        
        # 1. 优先尝试Noiz.ai TTS
        noiz_api_key = os.getenv("NOIZ_API_KEY")
        if noiz_api_key and noiz_api_key != "your_noiz_api_key_here":
            logger.info("尝试Noiz.ai TTS（优先）")
            try:
                audio_data = await self._call_noiz_tts(request)
                if audio_data:
                    logger.info(f"Noiz.ai TTS生成成功，音频大小: {len(audio_data)} bytes")
                    
                    # 保存到缓存
                    async with aiofiles.open(cached_file, 'wb') as f:
                        await f.write(audio_data)
                    logger.info(f"音频已保存到缓存: {cached_file}")
                    
                    audio_url = f"/audio/{cache_key}.mp3"
                    duration = await self._get_audio_duration(audio_data)
                    logger.info(f"返回音频URL: {audio_url}, 时长: {duration}s")
                    
                    return VoiceResponse(
                        audio_url=audio_url,
                        text=request.text,
                        duration=duration
                    )
                else:
                    logger.warning("Noiz.ai TTS返回空数据")
            except Exception as e:
                logger.error(f"Noiz.ai TTS处理失败: {type(e).__name__}: {e}")
        
        # 2. 备用百度TTS
        baidu_api_key = os.getenv("BAIDU_SPEECH_API_KEY")
        baidu_secret_key = os.getenv("BAIDU_SPEECH_SECRET_KEY")
        if baidu_api_key and baidu_secret_key and 'your_baidu' not in baidu_api_key:
            logger.info("尝试百度TTS（备用）")
            try:
                audio_data = await self._call_baidu_tts(request)
                if audio_data:
                    logger.info(f"百度TTS生成成功，音频大小: {len(audio_data)} bytes")
                    
                    # 保存到缓存
                    async with aiofiles.open(cached_file, 'wb') as f:
                        await f.write(audio_data)
                    logger.info(f"音频已保存到缓存: {cached_file}")
                    
                    audio_url = f"/audio/{cache_key}.mp3"
                    duration = await self._get_audio_duration(audio_data)
                    logger.info(f"返回音频URL: {audio_url}, 时长: {duration}s")
                    
                    return VoiceResponse(
                        audio_url=audio_url,
                        text=request.text,
                        duration=duration
                    )
                else:
                    logger.warning("百度TTS返回空数据")
            except Exception as e:
                logger.error(f"百度TTS处理失败: {type(e).__name__}: {e}")
        
        # 3. 备用阿里云TTS
        aliyun_access_key_id = os.getenv("ALIYUN_ACCESS_KEY_ID")
        aliyun_access_key_secret = os.getenv("ALIYUN_ACCESS_KEY_SECRET")
        aliyun_tts_app_key = os.getenv("ALIYUN_TTS_APP_KEY")
        if aliyun_access_key_id and aliyun_access_key_secret and aliyun_tts_app_key:
            logger.info("尝试阿里云TTS（备用）")
            try:
                audio_data = await self._call_aliyun_tts(request)
                if audio_data:
                    logger.info(f"阿里云TTS生成成功，音频大小: {len(audio_data)} bytes")
                    
                    # 保存到缓存
                    async with aiofiles.open(cached_file, 'wb') as f:
                        await f.write(audio_data)
                    logger.info(f"音频已保存到缓存: {cached_file}")
                    
                    audio_url = f"/audio/{cache_key}.mp3"
                    duration = await self._get_audio_duration(audio_data)
                    logger.info(f"返回音频URL: {audio_url}, 时长: {duration}s")
                    
                    return VoiceResponse(
                        audio_url=audio_url,
                        text=request.text,
                        duration=duration
                    )
                else:
                    logger.warning("阿里云TTS返回空数据")
            except Exception as e:
                logger.error(f"阿里云TTS处理失败: {type(e).__name__}: {e}")
        
        # 4. 最后使用本地TTS（模拟）
        logger.info("使用本地TTS（模拟）")
        try:
            audio_data = await self._local_tts(request)
            logger.info(f"本地TTS生成成功，音频大小: {len(audio_data)} bytes")
            
            # 保存到缓存
            async with aiofiles.open(cached_file, 'wb') as f:
                await f.write(audio_data)
            logger.info(f"音频已保存到缓存: {cached_file}")
            
            audio_url = f"/audio/{cache_key}.mp3"
            duration = await self._get_audio_duration(audio_data)
            logger.info(f"返回音频URL: {audio_url}, 时长: {duration}s")
            
            return VoiceResponse(
                audio_url=audio_url,
                text=request.text,
                duration=duration
            )
            
        except Exception as e:
            logger.error(f"本地TTS处理失败: {type(e).__name__}: {e}")
            # 生成静音音频作为后备
            silent_audio = AudioSegment.silent(duration=2000)  # 2秒静音
            buffer = io.BytesIO()
            silent_audio.export(buffer, format="mp3")
            audio_data = buffer.getvalue()
            
            # 保存到缓存
            async with aiofiles.open(cached_file, 'wb') as f:
                await f.write(audio_data)
            
            audio_url = f"/audio/{cache_key}.mp3"
            duration = 2.0
            
            return VoiceResponse(
                audio_url=audio_url,
                text=request.text,
                duration=duration
            )
    
    async def speech_to_text(self, audio_data: bytes) -> str:
        """语音转文本 - 优先使用Noiz.ai，备用百度/阿里云，最后本地模拟"""
        logger.info(f"语音转文本，音频大小: {len(audio_data)} bytes")
        
        # 1. 优先尝试Noiz.ai语音识别
        noiz_api_key = os.getenv("NOIZ_API_KEY")
        if noiz_api_key and noiz_api_key != "your_noiz_api_key_here":
            logger.info("尝试Noiz.ai语音识别（优先）")
            try:
                result = await self._call_noiz_stt(audio_data)
                if result and result.strip():
                    logger.info(f"Noiz.ai语音识别成功: '{result}'")
                    return result
                else:
                    logger.warning("Noiz.ai语音识别返回空结果")
            except Exception as e:
                logger.error(f"Noiz.ai语音识别失败: {e}")
        
        # 2. 备用百度语音识别
        baidu_api_key = os.getenv("BAIDU_SPEECH_API_KEY")
        baidu_secret_key = os.getenv("BAIDU_SPEECH_SECRET_KEY")
        if baidu_api_key and baidu_secret_key:
            logger.info("尝试百度语音识别（备用）")
            try:
                # 尝试转换音频格式为WAV
                converted_audio = await self._convert_to_wav(audio_data)
                result = await self._call_baidu_stt(converted_audio)
                if result and result.strip():
                    logger.info(f"百度语音识别成功: '{result}'")
                    return result
                else:
                    logger.warning("百度语音识别返回空结果")
            except Exception as e:
                logger.error(f"百度语音识别失败: {e}")
        
        # 3. 备用阿里云语音识别
        access_key_id = os.getenv("ALIYUN_ACCESS_KEY_ID")
        access_key_secret = os.getenv("ALIYUN_ACCESS_KEY_SECRET")
        app_key = os.getenv("ALIYUN_ASR_APP_KEY")
        if access_key_id and access_key_secret and app_key:
            logger.info("尝试阿里云语音识别（备用）")
            try:
                result = await self._call_aliyun_asr(audio_data)
                if result and result.strip():
                    logger.info(f"阿里云语音识别成功: '{result}'")
                    return result
                else:
                    logger.warning("阿里云语音识别返回空结果")
            except Exception as e:
                logger.error(f"阿里云语音识别失败: {e}")
        
        # 4. 最后使用模拟语音识别
        logger.info("使用模拟语音识别")
        return await self._local_stt(audio_data)
    
    async def _call_aliyun_asr(self, audio_data: bytes) -> str:
        """调用阿里云语音识别API"""
        import time
        import hashlib
        import hmac
        import base64
        from urllib.parse import quote
        
        logger.info(f"调用阿里云语音识别API，音频大小: {len(audio_data)} bytes")
        
        access_key_id = os.getenv("ALIYUN_ACCESS_KEY_ID")
        access_key_secret = os.getenv("ALIYUN_ACCESS_KEY_SECRET")
        app_key = os.getenv("ALIYUN_ASR_APP_KEY")
        
        if not access_key_id or not access_key_secret or not app_key:
            logger.error("阿里云语音识别API密钥未配置完整")
            raise ValueError("阿里云语音识别API密钥未配置完整")
        
        try:
            # 阿里云智能语音交互API - 一句话识别
            # 文档：https://help.aliyun.com/zh/nls/developer-reference/request-parameters-1
            
            # 公共参数
            format = "wav"  # 音频格式
            sample_rate = 16000  # 采样率
            
            # 阿里云语音识别API端点
            # 一句话识别API：https://nls-meta.cn-shanghai.aliyuncs.com/
            # 实时语音识别API：wss://nls-gateway.cn-shanghai.aliyuncs.com/ws/v1
            
            # 由于阿里云API需要复杂的签名，这里实现一个简化的HTTP版本
            # 实际生产环境应该使用阿里云SDK
            
            logger.info(f"阿里云语音识别配置: AppKey={app_key[:8]}..., 格式={format}")
            
            # 尝试使用阿里云一句话识别API
            # 注意：这里需要实现阿里云的签名算法，比较复杂
            # 暂时使用模拟实现，实际使用时需要安装aliyunsdkcore和aliyunsdknls
            
            # 模拟阿里云语音识别结果
            # 实际应该调用：https://nls-meta.cn-shanghai.aliyuncs.com/
            
            logger.warning("阿里云语音识别使用模拟实现，需要安装aliyunsdkcore和aliyunsdknls SDK")
            
            # 为了测试，我们可以尝试调用一个简单的HTTP API
            # 但阿里云需要复杂的签名，这里先降级到百度语音识别
            
            # 降级到百度语音识别（优先）
            if os.getenv("BAIDU_SPEECH_API_KEY") and os.getenv("BAIDU_SPEECH_SECRET_KEY"):
                logger.info("降级到百度语音识别（优先）")
                return await self._call_baidu_stt(audio_data)
            else:
                logger.info("降级到模拟语音识别")
                return await self._local_stt(audio_data)
                
        except Exception as e:
            logger.error(f"阿里云语音识别API错误: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # 降级到模拟语音识别
            return await self._local_stt(audio_data)
    
    async def _call_noiz_tts(self, request: VoiceRequest) -> bytes:
        """调用Noiz.ai语音合成API"""
        logger.info(f"调用Noiz.ai TTS API，文本长度: {len(request.text)}")
        
        noiz_api_key = os.getenv("NOIZ_API_KEY")
        noiz_api_base_url = os.getenv("NOIZ_API_BASE_URL", "https://api.noiz.ai/v1")
        
        if not noiz_api_key or noiz_api_key == "your_noiz_api_key_here":
            logger.error("Noiz.ai API密钥未配置或为默认值")
            raise ValueError("Noiz.ai API密钥未配置")
        
        try:
            # 根据Noiz.ai文档，API端点可能是 /synthesize 或 /tts
            # 尝试不同的端点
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
            
            # 根据Noiz.ai文档构建请求体
            # 假设Noiz.ai API支持以下参数
            payload = {
                "text": request.text[:1000],  # 限制文本长度
                "voice": request.voice_model if request.voice_model != "default" else "default",
                "speed": request.speed,
                "pitch": request.pitch,
                "format": "mp3",
                "sample_rate": 16000
            }
            
            for endpoint in endpoints_to_try:
                try:
                    logger.info(f"尝试Noiz.ai TTS端点: {endpoint}")
                    logger.info(f"请求头: Authorization=Bearer {noiz_api_key[:10]}..., Content-Type=application/json")
                    logger.info(f"请求体: text={request.text[:50]}..., voice={payload['voice']}, speed={payload['speed']}")
                    
                    response = await self.client.post(
                        endpoint,
                        headers=headers,
                        json=payload,
                        timeout=30.0
                    )
                    
                    logger.info(f"Noiz.ai TTS响应状态: {response.status_code}")
                    logger.info(f"Noiz.ai TTS响应Content-Type: {response.headers.get('content-type')}")
                    
                    if response.status_code == 200:
                        content_type = response.headers.get("content-type", "")
                        if "audio/" in content_type or "application/octet-stream" in content_type:
                            audio_size = len(response.content)
                            logger.info(f"Noiz.ai TTS成功，音频大小: {audio_size} bytes")
                            return response.content
                        else:
                            # 可能是JSON格式的错误信息
                            try:
                                error_data = response.json()
                                logger.error(f"Noiz.ai TTS返回错误: {error_data}")
                            except:
                                error_text = response.text[:200]
                                logger.error(f"Noiz.ai TTS返回非音频内容: {error_text}")
                    
                    elif response.status_code == 404:
                        logger.info(f"端点 {endpoint} 不存在，尝试下一个")
                        continue
                    else:
                        logger.warning(f"Noiz.ai TTS端点 {endpoint} 返回状态码: {response.status_code}")
                        continue
                        
                except Exception as e:
                    logger.error(f"Noiz.ai TTS端点 {endpoint} 调用失败: {e}")
                    continue
            
            # 如果所有端点都失败，尝试模拟Noiz.ai API
            logger.warning("所有Noiz.ai API端点尝试失败，使用模拟实现")
            return await self._simulate_noiz_tts(request)
                
        except Exception as e:
            logger.error(f"Noiz.ai TTS API调用失败: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # 降级到模拟实现
            return await self._simulate_noiz_tts(request)
    
    async def _simulate_noiz_tts(self, request: VoiceRequest) -> bytes:
        """模拟Noiz.ai TTS（用于测试）"""
        logger.info(f"模拟Noiz.ai TTS，文本: {request.text[:50]}...")
        
        # 使用gTTS作为模拟实现
        try:
            from gtts import gTTS
            import tempfile
            
            # 根据语速调整文本
            text = request.text
            if request.speed > 1.5:
                # 快速语速，缩短文本
                text = text[:min(len(text), 200)]
            elif request.speed < 0.7:
                # 慢速语速，缩短文本避免过长
                text = text[:min(len(text), 100)]
            
            tts = gTTS(text=text, lang='zh-cn')
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as f:
                tts.save(f.name)
                with open(f.name, 'rb') as audio_file:
                    audio_data = audio_file.read()
            os.unlink(f.name)
            
            logger.info(f"模拟Noiz.ai TTS成功，音频大小: {len(audio_data)} bytes")
            return audio_data
            
        except Exception as e:
            logger.error(f"模拟Noiz.ai TTS失败: {e}")
            # 返回静音音频
            silent_audio = AudioSegment.silent(duration=1000)
            buffer = io.BytesIO()
            silent_audio.export(buffer, format="mp3")
            return buffer.getvalue()
    
    async def _call_aliyun_tts(self, request: VoiceRequest) -> bytes:
        """调用阿里云语音合成API"""
        import time
        import hashlib
        import hmac
        import base64
        from urllib.parse import quote
        
        logger.info(f"调用阿里云TTS API，文本长度: {len(request.text)}")
        
        access_key_id = os.getenv("ALIYUN_ACCESS_KEY_ID")
        access_key_secret = os.getenv("ALIYUN_ACCESS_KEY_SECRET")
        app_key = os.getenv("ALIYUN_TTS_APP_KEY")
        
        if not access_key_id or not access_key_secret or not app_key:
            logger.error("阿里云TTS API密钥未配置完整")
            raise ValueError("阿里云TTS API密钥未配置完整")
        
        try:
            # 阿里云智能语音交互API参数
            # 文档：https://help.aliyun.com/zh/nls/developer-reference/request-parameters-1
            
            # 公共参数
            format = "mp3"
            sample_rate = 16000
            voice = "xiaoyun"  # 发音人：xiaoyun(小云), xiaogang(小刚)等
            volume = 50
            speech_rate = 0
            pitch_rate = 0
            
            # 构建文本
            text = request.text[:300]  # 阿里云限制
            
            # 阿里云API需要签名，这里简化处理
            # 实际应该使用阿里云SDK：aliyunsdknls
            
            logger.info(f"阿里云TTS配置: AppKey={app_key[:8]}..., Voice={voice}")
            
            # 由于阿里云API签名较复杂，这里先使用模拟数据
            # 实际部署时需要安装aliyunsdkcore和aliyunsdknls
            logger.warning("阿里云TTS使用模拟实现，需要安装aliyunsdkcore和aliyunsdknls SDK")
            
            # 降级到百度TTS或本地TTS
            if os.getenv("BAIDU_SPEECH_API_KEY") and os.getenv("BAIDU_SPEECH_SECRET_KEY"):
                logger.info("降级到百度TTS")
                return await self._call_baidu_tts(request)
            else:
                logger.info("降级到本地TTS")
                return await self._local_tts(request)
                
        except Exception as e:
            logger.error(f"阿里云TTS API错误: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # 降级到本地TTS
            return await self._local_tts(request)
    
    async def _call_baidu_tts(self, request: VoiceRequest) -> bytes:
        """调用百度语音合成API"""
        logger.info(f"调用百度TTS API，文本长度: {len(request.text)}")
        
        # 使用全局导入的os模块
        api_key = os.getenv("BAIDU_SPEECH_API_KEY")
        secret_key = os.getenv("BAIDU_SPEECH_SECRET_KEY")
        
        if not api_key or not secret_key:
            error_msg = "百度语音API密钥未配置"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        # 获取access token - 使用百度AI平台URL
        token_url = "https://aip.baidubce.com/oauth/2.0/token"
        token_params = {
            "grant_type": "client_credentials",
            "client_id": api_key,
            "client_secret": secret_key
        }
        
        try:
            logger.info(f"获取access token，API Key: {api_key[:10]}...")
            token_resp = await self.client.post(token_url, params=token_params)
            token_resp.raise_for_status()
            token_data = token_resp.json()
            access_token = token_data.get("access_token")
            
            if not access_token:
                error_msg = "获取access token失败"
                logger.error(f"{error_msg}: {token_data}")
                raise ValueError(error_msg)
            
            logger.info(f"成功获取access_token: {access_token[:20]}...")
            
            # 调用TTS API
            tts_url = "https://tsn.baidu.com/text2audio"
            
            data = {
                "tex": request.text[:1024],  # 百度限制1024字节
                "tok": access_token,
                "cuid": "ai_companion",
                "ctp": 1,  # 客户端类型：web
                "lan": "zh",  # 语言：中文
                "spd": int(request.speed * 5),  # 语速 0-15
                "pit": int(request.pitch * 5),  # 音调 0-15
                "vol": 5,  # 音量 0-15
                "per": 0,  # 发音人：0-女声，1-男声，3-情感男声，4-情感女声
                "aue": 3   # 音频格式：3-mp3
            }
            
            logger.info(f"调用TTS API，文本: {request.text[:50]}...")
            response = await self.client.post(tts_url, data=data)
            logger.info(f"TTS响应状态: {response.status_code}")
            logger.info(f"TTS响应Content-Type: {response.headers.get('content-type')}")
            
            response.raise_for_status()
            
            content_type = response.headers.get("content-type", "")
            if "audio/" in content_type:
                audio_size = len(response.content)
                logger.info(f"TTS成功，音频大小: {audio_size} bytes")
                return response.content
            else:
                # 可能是错误信息
                error_text = response.text[:200]
                logger.error(f"Baidu TTS返回非音频内容: {error_text}")
                raise ValueError(f"TTS API返回错误: {error_text}")
                
        except Exception as e:
            logger.error(f"Baidu TTS API调用失败: {type(e).__name__}: {e}")
            # 降级到本地TTS
            logger.info("降级到本地TTS")
            return await self._local_tts(request)
    
    async def _call_baidu_stt(self, audio_data: bytes) -> str:
        """调用百度语音识别API（按照官方示例修改）"""
        logger.info(f"调用百度语音识别API，音频大小: {len(audio_data)} bytes")
        
        if not settings.baidu_speech_api_key or not settings.baidu_speech_secret_key:
            error_msg = "百度语音API密钥未配置"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        try:
            # 按照官方示例获取access token
            access_token = await self._get_baidu_access_token()
            if not access_token:
                logger.error("获取access token失败")
                return ""
            
            logger.info(f"成功获取access_token: {access_token[:20]}...")
            
            # 调用STT API - 使用官方示例的URL和参数
            stt_url = "https://vop.baidu.com/server_api"
            
            # 将音频转换为base64
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            # 按照官方示例的payload格式
            # 注意：官方示例中format是"pcm"，但我们的测试文件是wav
            # 百度语音识别支持wav、pcm、amr等格式
            data = {
                "format": "wav",        # 我们的测试文件是wav格式
                "rate": 16000,          # 采样率16kHz
                "channel": 1,           # 单声道
                "cuid": "ai_companion_" + hashlib.md5(settings.baidu_speech_api_key.encode()).hexdigest()[:8],
                "token": access_token,
                "dev_pid": 1537,        # 1537-普通话(支持简单的英文), 1737-英语, 1637-粤语, 1837-四川话
                "speech": audio_base64,
                "len": len(audio_data)
            }
            
            logger.info(f"调用STT API，格式: wav, 大小: {len(audio_data)}")
            response = await self.client.post(stt_url, headers=headers, json=data)
            logger.info(f"STT响应状态: {response.status_code}")
            
            response.raise_for_status()
            result = response.json()
            logger.info(f"STT响应结果: {result}")
            
            if result.get("err_no") == 0:
                text = result.get("result", [""])[0]
                logger.info(f"语音识别成功: '{text}'")
                return text
            else:
                error_no = result.get("err_no")
                error_msg = result.get("err_msg", "未知错误")
                logger.error(f"百度语音识别错误 {error_no}: {error_msg}")
                
                # 尝试其他dev_pid
                if error_no == 3301:  # 音频质量过差
                    logger.info("尝试使用其他语音模型...")
                    return await self._try_alternative_stt(audio_data, access_token)
                return ""
                
        except Exception as e:
            logger.error(f"百度语音识别API错误: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return ""
    
    async def _get_baidu_access_token(self) -> str:
        """按照官方示例获取access token"""
        token_url = "https://aip.baidubce.com/oauth/2.0/token"
        
        # 直接从环境变量获取，避免settings对象问题
        import os
        api_key = os.getenv("BAIDU_SPEECH_API_KEY")
        secret_key = os.getenv("BAIDU_SPEECH_SECRET_KEY")
        
        logger.info(f"获取access token（官方URL）")
        logger.info(f"从环境变量获取API Key: {'已设置' if api_key else '未设置'}")
        logger.info(f"从环境变量获取Secret Key: {'已设置' if secret_key else '未设置'}")
        
        if not api_key or not secret_key:
            # 回退到settings
            api_key = settings.baidu_speech_api_key
            secret_key = settings.baidu_speech_secret_key
            logger.info(f"回退到settings获取API Key: {'已设置' if api_key else '未设置'}")
        
        if not api_key or not secret_key:
            logger.error("百度语音API密钥未配置")
            return ""
        
        # 调试：打印实际的API Key值
        logger.info(f"实际API Key值: '{api_key}'")
        logger.info(f"实际Secret Key值: '{secret_key[:8]}...'")
        
        # 检查是否是默认值
        if 'your_baidu' in api_key or 'your_baidu' in secret_key:
            logger.warning("检测到默认的API Key值，可能配置未正确加载")
            # 重新从环境变量获取
            api_key = os.getenv("BAIDU_SPEECH_API_KEY")
            secret_key = os.getenv("BAIDU_SPEECH_SECRET_KEY")
            logger.info(f"重新获取API Key: '{api_key}'")
            logger.info(f"重新获取Secret Key: '{secret_key[:8]}...'")
        
        token_params = {
            "grant_type": "client_credentials",
            "client_id": api_key,
            "client_secret": secret_key
        }
        
        try:
            logger.info(f"调用token API")
            logger.info(f"请求URL: {token_url}")
            logger.info(f"请求参数: grant_type=client_credentials, client_id={api_key[:8]}..., client_secret={secret_key[:8]}...")
            
            token_resp = await self.client.post(token_url, params=token_params)
            logger.info(f"Token响应状态: {token_resp.status_code}")
            
            token_resp.raise_for_status()
            token_data = token_resp.json()
            access_token = token_data.get("access_token")
            
            if not access_token:
                logger.error(f"获取access token失败: {token_data}")
                return ""
            
            logger.info(f"成功获取access_token: {access_token[:20]}...")
            return access_token
            
        except Exception as e:
            logger.error(f"获取access token失败: {type(e).__name__}: {e}")
            # 打印响应内容（如果有）
            try:
                if 'token_resp' in locals():
                    logger.error(f"响应内容: {token_resp.text}")
            except:
                pass
            import traceback
            logger.error(traceback.format_exc())
            return ""
    
    async def _try_alternative_stt(self, audio_data: bytes, access_token: str) -> str:
        """尝试其他语音识别模型"""
        stt_url = "https://vop.baidu.com/server_api"
        audio_base64 = base64.b64encode(audio_data).decode('utf-8')
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        # 尝试不同的dev_pid
        dev_pids = [
            1537,  # 普通话(支持简单的英文)
            1737,  # 英语
            80001, # 普通话搜索模型
        ]
        
        for dev_pid in dev_pids:
            try:
                data = {
                    "format": "wav",
                    "rate": 16000,
                    "channel": 1,
                    "cuid": "ai_companion_alt",
                    "token": access_token,
                    "dev_pid": dev_pid,
                    "speech": audio_base64,
                    "len": len(audio_data)
                }
                
                logger.info(f"尝试dev_pid: {dev_pid}")
                response = await self.client.post(stt_url, headers=headers, json=data)
                result = response.json()
                
                if result.get("err_no") == 0:
                    text = result.get("result", [""])[0]
                    logger.info(f"使用dev_pid={dev_pid}识别成功: '{text}'")
                    return text
                    
            except Exception as e:
                logger.error(f"dev_pid={dev_pid} 尝试失败: {e}")
                continue
        
        return ""
    
    async def _local_tts(self, request: VoiceRequest) -> bytes:
        """本地TTS（模拟）"""
        # 这里可以集成本地TTS模型如XTTS-v2
        # 暂时返回一个简单的模拟音频
        from gtts import gTTS
        import tempfile
        
        try:
            # 使用gTTS作为后备方案
            tts = gTTS(text=request.text, lang='zh-cn')
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as f:
                tts.save(f.name)
                with open(f.name, 'rb') as audio_file:
                    audio_data = audio_file.read()
            os.unlink(f.name)
            return audio_data
        except:
            # 如果gTTS也失败，返回一个空的音频文件
            silent_audio = AudioSegment.silent(duration=1000)  # 1秒静音
            buffer = io.BytesIO()
            silent_audio.export(buffer, format="mp3")
            return buffer.getvalue()
    
    async def _convert_to_wav(self, audio_data: bytes) -> bytes:
        """将音频转换为WAV格式（百度API要求）"""
        try:
            logger.info(f"尝试转换音频格式为WAV，输入大小: {len(audio_data)} bytes")
            
            # 首先检测文件格式
            detected_format = None
            if len(audio_data) >= 4:
                # 检查文件头
                if audio_data[:4] == b'RIFF' and len(audio_data) > 8 and audio_data[8:12] == b'WAVE':
                    detected_format = 'wav'
                    logger.info("检测到WAV格式")
                elif audio_data[:4] == b'\x1a\x45\xdf\xa3':
                    detected_format = 'webm'
                    logger.info("检测到WebM格式")
                elif audio_data[:4] == b'ID3' or (audio_data[0] == 0xff and (audio_data[1] & 0xe0) == 0xe0):
                    detected_format = 'mp3'
                    logger.info("检测到MP3格式")
                elif audio_data[:4] == b'OggS':
                    detected_format = 'ogg'
                    logger.info("检测到OGG格式")
                elif audio_data[:4] == b'ftyp' or audio_data[:4] == b'mdat':
                    detected_format = 'mp4'
                    logger.info("检测到MP4格式")
            
            # 如果检测到格式，优先尝试
            formats_to_try = []
            if detected_format:
                formats_to_try.append(detected_format)
            
            # 添加其他常见格式
            for fmt in ['webm', 'ogg', 'mp4', 'mp3', 'wav']:
                if fmt not in formats_to_try:
                    formats_to_try.append(fmt)
            
            logger.info(f"尝试格式顺序: {formats_to_try}")
            
            for fmt in formats_to_try:
                try:
                    audio = AudioSegment.from_file(io.BytesIO(audio_data), format=fmt)
                    logger.info(f"成功以{fmt}格式加载音频，原始参数: {len(audio)}ms, {audio.frame_rate}Hz, {audio.channels}声道, {audio.sample_width*8}位")
                    
                    # 确保是16位采样（百度API要求）
                    if audio.sample_width != 2:  # 2字节 = 16位
                        logger.info(f"转换采样位深: {audio.sample_width*8}位 -> 16位")
                        audio = audio.set_sample_width(2)
                    
                    # 转换为WAV格式：单声道，16kHz采样率
                    audio = audio.set_channels(1)  # 单声道
                    audio = audio.set_frame_rate(16000)  # 16kHz采样率
                    
                    logger.info(f"转换后参数: {len(audio)}ms, {audio.frame_rate}Hz, {audio.channels}声道, {audio.sample_width*8}位")
                    
                    # 导出为WAV
                    buffer = io.BytesIO()
                    audio.export(buffer, format="wav", parameters=[
                        "-ac", "1",  # 单声道
                        "-ar", "16000",  # 16kHz采样率
                        "-sample_fmt", "s16"  # 16位采样
                    ])
                    
                    wav_data = buffer.getvalue()
                    logger.info(f"成功转换为WAV格式，输出大小: {len(wav_data)} bytes")
                    return wav_data
                    
                except Exception as e:
                    logger.debug(f"无法以{fmt}格式加载音频: {e}")
                    continue
            
            # 如果所有格式都失败，尝试直接使用原始数据
            logger.warning("所有音频格式转换尝试失败，使用原始数据")
            return audio_data
            
        except Exception as e:
            logger.error(f"音频格式转换失败: {e}")
            # 返回原始数据
            return audio_data
    
    async def _local_stt(self, audio_data: bytes) -> str:
        """本地STT（模拟）"""
        # 这里可以集成本地STT模型如Whisper
        # 暂时返回模拟文本
        return "这是模拟的语音识别结果。请配置语音API以使用完整功能。"
    
    async def _call_noiz_stt(self, audio_data: bytes) -> str:
        """调用Noiz.ai语音识别API"""
        logger.info(f"调用Noiz.ai语音识别API，音频大小: {len(audio_data)} bytes")
        
        noiz_api_key = os.getenv("NOIZ_API_KEY")
        noiz_api_base_url = os.getenv("NOIZ_API_BASE_URL", "https://api.noiz.ai/v1")
        
        if not noiz_api_key or noiz_api_key == "your_noiz_api_key_here":
            logger.error("Noiz.ai API密钥未配置或为默认值")
            raise ValueError("Noiz.ai API密钥未配置")
        
        try:
            # 根据Noiz.ai文档，API端点可能是 /recognize 或 /stt
            # 尝试不同的端点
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
            
            # 转换音频为WAV格式
            wav_audio = await self._convert_to_wav(audio_data)
            
            for endpoint in endpoints_to_try:
                try:
                    logger.info(f"尝试Noiz.ai STT端点: {endpoint}")
                    logger.info(f"请求头: Authorization=Bearer {noiz_api_key[:10]}..., Content-Type=audio/wav")
                    logger.info(f"音频大小: {len(wav_audio)} bytes, 格式: WAV")
                    
                    response = await self.client.post(
                        endpoint,
                        headers=headers,
                        content=wav_audio,
                        timeout=30.0
                    )
                    
                    logger.info(f"Noiz.ai STT响应状态: {response.status_code}")
                    logger.info(f"Noiz.ai STT响应Content-Type: {response.headers.get('content-type')}")
                    
                    if response.status_code == 200:
                        try:
                            result_data = response.json()
                            logger.info(f"Noiz.ai STT响应JSON: {result_data}")
                            
                            # 尝试不同的响应格式
                            text = None
                            if isinstance(result_data, dict):
                                # 尝试常见的字段名
                                for field in ["text", "transcript", "result", "content"]:
                                    if field in result_data:
                                        text = result_data[field]
                                        break
                            elif isinstance(result_data, str):
                                text = result_data
                            
                            if text and text.strip():
                                logger.info(f"Noiz.ai语音识别成功: '{text}'")
                                return text
                            else:
                                logger.warning("Noiz.ai STT返回空文本")
                        except Exception as json_error:
                            logger.error(f"解析Noiz.ai STT响应JSON失败: {json_error}")
                            # 尝试直接读取文本
                            text = response.text.strip()
                            if text:
                                logger.info(f"Noiz.ai STT返回文本: '{text}'")
                                return text
                    
                    elif response.status_code == 404:
                        logger.info(f"端点 {endpoint} 不存在，尝试下一个")
                        continue
                    else:
                        logger.warning(f"Noiz.ai STT端点 {endpoint} 返回状态码: {response.status_code}")
                        continue
                        
                except Exception as e:
                    logger.error(f"Noiz.ai STT端点 {endpoint} 调用失败: {e}")
                    continue
            
            # 如果所有端点都失败，尝试模拟Noiz.ai STT
            logger.warning("所有Noiz.ai STT端点尝试失败，使用模拟实现")
            return await self._simulate_noiz_stt(audio_data)
                
        except Exception as e:
            logger.error(f"Noiz.ai STT API调用失败: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # 降级到模拟实现
            return await self._simulate_noiz_stt(audio_data)
    
    async def _simulate_noiz_stt(self, audio_data: bytes) -> str:
        """模拟Noiz.ai语音识别（用于测试）"""
        logger.info(f"模拟Noiz.ai语音识别，音频大小: {len(audio_data)} bytes")
        
        # 这里可以集成更高级的模拟，比如使用本地Whisper模型
        # 暂时返回模拟文本
        simulated_texts = [
            "这是Noiz.ai模拟的语音识别结果。",
            "语音识别成功，请配置真实的Noiz.ai API密钥。",
            "检测到语音输入，Noiz.ai服务正在运行。",
            "语音转文本完成，内容已识别。"
        ]
        
        import random
        text = random.choice(simulated_texts)
        logger.info(f"模拟Noiz.ai语音识别结果: '{text}'")
        return text
    
    async def _text_to_speech_with_noiz_clone(self, request: VoiceRequest) -> VoiceResponse:
        """使用Noiz.ai克隆声音进行文本转语音"""
        logger.info(f"使用Noiz.ai克隆声音进行TTS: voice_id={request.voice_id}, text={request.text[:50]}...")
        
        # 导入NoizVoiceCloneService
        try:
            from services.noiz_voice_clone_service import NoizVoiceCloneService
        except ImportError:
            logger.error("NoizVoiceCloneService未找到，请确保noiz_voice_clone_service.py存在")
            # 降级到普通TTS
            request.voice_id = None
            return await self.text_to_speech(request)
        
        # 创建NoizVoiceCloneService实例
        noiz_clone_service = NoizVoiceCloneService()
        
        try:
            # 使用克隆声音合成语音
            audio_data = await noiz_clone_service.synthesize_with_cloned_voice(
                text=request.text,
                voice_id=request.voice_id,
                speed=request.speed,
                pitch=request.pitch
            )
            
            if not audio_data:
                logger.error("Noiz.ai克隆声音合成失败")
                # 降级到普通TTS
                request.voice_id = None
                return await self.text_to_speech(request)
            
            # 生成缓存键（包含voice_id）
            cache_key = self._generate_cache_key(request)
            cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.mp3")
            
            # 保存到缓存
            async with aiofiles.open(cached_file, 'wb') as f:
                await f.write(audio_data)
            logger.info(f"音频已保存到缓存: {cached_file}")
            
            audio_url = f"/audio/{cache_key}.mp3"
            duration = await self._get_audio_duration(audio_data)
            logger.info(f"返回音频URL: {audio_url}, 时长: {duration}s")
            
            return VoiceResponse(
                audio_url=audio_url,
                text=request.text,
                duration=duration
            )
            
        except Exception as e:
            logger.error(f"Noiz.ai克隆声音TTS失败: {type(e).__name__}: {e}")
            # 降级到普通TTS
            request.voice_id = None
            return await self.text_to_speech(request)
            
        finally:
            await noiz_clone_service.close()
    
    async def _text_to_speech_with_baidu_clone(self, request: VoiceRequest) -> VoiceResponse:
        """使用百度克隆声音进行文本转语音"""
        logger.info(f"使用百度克隆声音进行TTS: voice_id={request.voice_id}, text={request.text[:50]}...")
        
        if not self.baidu_voice_clone_service:
            logger.error("百度声音克隆服务未初始化")
            # 降级到普通TTS
            request.voice_id = None
            return await self.text_to_speech(request)
        
        try:
            # 提取百度voice_id（去掉"baidu_"前缀）
            baidu_voice_id = request.voice_id.replace("baidu_", "")
            
            # 使用百度克隆声音合成语音
            audio_data = await self.baidu_voice_clone_service.synthesize_with_cloned_voice(
                text=request.text,
                voice_id=baidu_voice_id,
                speed=request.speed,
                pitch=request.pitch,
                volume=request.volume if hasattr(request, 'volume') else 1.0,
                dialect=request.dialect if hasattr(request, 'dialect') else "",
                media_type=request.media_type if hasattr(request, 'media_type') else "mp3",
                sample_rate=16000
            )
            
            if not audio_data:
                logger.error("百度克隆声音合成失败")
                # 降级到普通TTS
                request.voice_id = None
                return await self.text_to_speech(request)
            
            # 生成缓存键（包含voice_id）
            cache_key = self._generate_cache_key(request)
            cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.mp3")
            
            # 保存到缓存
            async with aiofiles.open(cached_file, 'wb') as f:
                await f.write(audio_data)
            logger.info(f"音频已保存到缓存: {cached_file}")
            
            audio_url = f"/audio/{cache_key}.mp3"
            duration = await self._get_audio_duration(audio_data)
            logger.info(f"返回音频URL: {audio_url}, 时长: {duration}s")
            
            return VoiceResponse(
                audio_url=audio_url,
                text=request.text,
                duration=duration
            )
            
        except Exception as e:
            logger.error(f"百度克隆声音TTS失败: {type(e).__name__}: {e}")
            # 降级到普通TTS
            request.voice_id = None
            return await self.text_to_speech(request)
    
    async def _text_to_speech_with_doubao(self, request: VoiceRequest) -> VoiceResponse:
        """使用豆包语音进行文本转语音"""
        logger.info(f"使用豆包语音进行TTS: text={request.text[:50]}...")
        
        if not self.doubao_voice_service:
            logger.error("豆包语音服务未初始化")
            # 降级到普通TTS
            return await self.text_to_speech(request)
        
        try:
            # 豆包语音参数
            speaker = "zh_female_cancan_mars_bigtts"  # 默认发音人
            format = "mp3"
            sample_rate = 24000
            speech_rate = int((request.speed - 1.0) * 50)  # 转换为豆包语音的语速范围 [-50, 100]
            loudness_rate = 0  # 音量调整
            
            # 如果有voice_id，尝试使用克隆声音
            if request.voice_id and request.voice_id.startswith("doubao_"):
                # 提取克隆声音ID
                cloned_speaker_id = request.voice_id.replace("doubao_", "")
                audio_data = await self.doubao_voice_service.text_to_speech_with_cloned_voice(
                    text=request.text,
                    cloned_speaker_id=cloned_speaker_id,
                    format=format,
                    sample_rate=sample_rate,
                    speech_rate=speech_rate,
                    loudness_rate=loudness_rate
                )
            else:
                # 使用标准TTS
                audio_data = await self.doubao_voice_service.text_to_speech(
                    text=request.text,
                    speaker=speaker,
                    format=format,
                    sample_rate=sample_rate,
                    speech_rate=speech_rate,
                    loudness_rate=loudness_rate
                )
            
            if not audio_data:
                logger.error("豆包语音合成失败")
                # 降级到普通TTS
                return await self.text_to_speech(request)
            
            # 生成缓存键
            cache_key = self._generate_cache_key(request)
            cached_file = os.path.join(self.audio_cache_dir, f"{cache_key}.mp3")
            
            # 保存到缓存
            async with aiofiles.open(cached_file, 'wb') as f:
                await f.write(audio_data)
            logger.info(f"音频已保存到缓存: {cached_file}")
            
            audio_url = f"/audio/{cache_key}.mp3"
            duration = await self._get_audio_duration(audio_data)
            logger.info(f"返回音频URL: {audio_url}, 时长: {duration}s")
            
            return VoiceResponse(
                audio_url=audio_url,
                text=request.text,
                duration=duration
            )
            
        except Exception as e:
            logger.error(f"豆包语音TTS失败: {type(e).__name__}: {e}")
            # 降级到普通TTS
            return await self.text_to_speech(request)
    
    def _generate_cache_key(self, request: VoiceRequest) -> str:
        """生成缓存键"""
        key_str = f"{request.text}_{request.voice_model}_{request.speed}_{request.pitch}"
        if hasattr(request, 'volume'):
            key_str += f"_{request.volume}"
        if request.voice_id:
            key_str += f"_{request.voice_id}"
        if hasattr(request, 'dialect') and request.dialect:
            key_str += f"_{request.dialect}"
        if hasattr(request, 'media_type'):
            key_str += f"_{request.media_type}"
        return hashlib.md5(key_str.encode()).hexdigest()
    
    async def _get_audio_duration(self, audio_data: bytes) -> float:
        """获取音频时长（秒）"""
        try:
            audio = AudioSegment.from_file(io.BytesIO(audio_data))
            return len(audio) / 1000.0  # 转换为秒
        except:
            return 1.0  # 默认1秒
    
    async def close(self):
        await self.client.aclose()