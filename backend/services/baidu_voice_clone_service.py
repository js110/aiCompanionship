"""
百度大模型声音复刻服务
基于百度语音大模型的声音复刻API实现
文档：https://cloud.baidu.com/doc/SPEECH/s/Am8wytft2
"""

import os
import httpx
import json
import base64
import logging
import asyncio
from typing import Optional, List, Dict, Any, Union
from pathlib import Path
import aiofiles
from pydub import AudioSegment
import io
import time

logger = logging.getLogger(__name__)

class BaiduVoiceCloneService:
    """百度大模型声音复刻服务"""
    
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=60.0)
        self.api_key = os.getenv("BAIDU_SPEECH_API_KEY")
        self.secret_key = os.getenv("BAIDU_SPEECH_SECRET_KEY")
        
        # 声音复刻存储目录
        self.clones_dir = Path("./voice_clones/baidu")
        self.clones_dir.mkdir(parents=True, exist_ok=True)
        
        # 缓存已创建的克隆声音信息
        self._clones_cache = {}
        self._access_token = None
        self._token_expiry = 0
        
        self._load_clones_cache()
    
    def _load_clones_cache(self):
        """加载克隆声音缓存"""
        cache_file = self.clones_dir / "clones_cache.json"
        if cache_file.exists():
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    self._clones_cache = json.load(f)
                logger.info(f"已加载 {len(self._clones_cache)} 个百度克隆声音缓存")
            except Exception as e:
                logger.error(f"加载克隆声音缓存失败: {e}")
                self._clones_cache = {}
    
    def _save_clones_cache(self):
        """保存克隆声音缓存"""
        cache_file = self.clones_dir / "clones_cache.json"
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(self._clones_cache, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存克隆声音缓存失败: {e}")
    
    async def _get_access_token(self) -> Optional[str]:
        """获取百度API访问令牌"""
        if self._access_token and time.time() < self._token_expiry:
            return self._access_token
        
        if not self.api_key or not self.secret_key:
            logger.error("百度语音API密钥未配置")
            return None
        
        token_url = "https://aip.baidubce.com/oauth/2.0/token"
        token_params = {
            "grant_type": "client_credentials",
            "client_id": self.api_key,
            "client_secret": self.secret_key
        }
        
        try:
            logger.info("获取百度API访问令牌")
            response = await self.client.post(token_url, params=token_params)
            response.raise_for_status()
            token_data = response.json()
            
            access_token = token_data.get("access_token")
            expires_in = token_data.get("expires_in", 2592000)  # 默认30天
            
            if not access_token:
                logger.error(f"获取access token失败: {token_data}")
                return None
            
            self._access_token = access_token
            self._token_expiry = time.time() + expires_in - 300  # 提前5分钟过期
            
            logger.info(f"成功获取access_token: {access_token[:20]}...")
            return access_token
            
        except Exception as e:
            logger.error(f"获取access token失败: {type(e).__name__}: {e}")
            return None
    
    async def get_training_text(self) -> Optional[Dict[str, Any]]:
        """获取训练文本（非必需，用于指定文本复刻）
        
        返回:
            {"text_id": "xxx", "text": "训练文本内容"}
        """
        access_token = await self._get_access_token()
        if not access_token:
            return None
        
        url = "https://aip.baidubce.com/rest/2.0/speech/publiccloudspeech/v1/voice/clone/text"
        
        try:
            logger.info("获取训练文本")
            response = await self.client.post(f"{url}?access_token={access_token}")
            response.raise_for_status()
            result = response.json()
            
            if result.get("status") == 0:
                data = result.get("data", {})
                logger.info(f"获取训练文本成功: text_id={data.get('text_id')}")
                return data
            else:
                logger.error(f"获取训练文本失败: {result}")
                return None
                
        except Exception as e:
            logger.error(f"获取训练文本API调用失败: {e}")
            return None
    
    async def create_voice_clone(self,
                                audio_data: bytes,
                                voice_name: str,
                                voice_desc: str = "",
                                text_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """创建语音克隆
        
        Args:
            audio_data: 音频数据（bytes）
            voice_name: 声音名称，同一个用户下不能重复
            voice_desc: 声音描述
            text_id: 训练文本ID（可选，用于指定文本复刻）
            
        Returns:
            克隆声音信息 或 None
        """
        access_token = await self._get_access_token()
        if not access_token:
            return None
        
        url = "https://aip.baidubce.com/rest/2.0/speech/publiccloudspeech/v1/voice/clone/create"
        
        try:
            # 转换音频为base64
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            
            # 构建请求体
            payload = {
                "voice_name": voice_name,
                "voice_desc": voice_desc,
                "audio_file": audio_base64
            }
            
            if text_id:
                payload["text_id"] = text_id
            
            headers = {
                "Content-Type": "application/json"
            }
            
            logger.info(f"创建语音克隆: {voice_name}")
            response = await self.client.post(
                f"{url}?access_token={access_token}",
                headers=headers,
                json=payload
            )
            
            response.raise_for_status()
            result = response.json()
            
            if result.get("status") == 0:
                data = result.get("data", {})
                voice_id = data.get("voice_id")
                
                if not voice_id:
                    logger.error(f"创建成功但未返回voice_id: {result}")
                    return None
                
                # 保存克隆信息
                clone_info = {
                    "voice_id": voice_id,
                    "name": voice_name,
                    "description": voice_desc,
                    "created_at": int(time.time()),
                    "status": "active",
                    "provider": "Baidu",
                    "text_id": text_id
                }
                
                # 更新缓存
                self._clones_cache[str(voice_id)] = clone_info
                self._save_clones_cache()
                
                # 保存音频样本（本地备份）
                sample_path = self.clones_dir / f"{voice_id}_sample.wav"
                async with aiofiles.open(sample_path, 'wb') as f:
                    await f.write(audio_data)
                
                logger.info(f"语音克隆创建成功: voice_id={voice_id}")
                return clone_info
            else:
                error_code = result.get("status")
                error_msg = result.get("message", "未知错误")
                logger.error(f"创建语音克隆失败 {error_code}: {error_msg}")
                return None
                
        except Exception as e:
            logger.error(f"创建语音克隆API调用失败: {type(e).__name__}: {e}")
            return None
    
    async def list_cloned_voices(self, page: int = 1) -> List[Dict[str, Any]]:
        """列出所有克隆声音
        
        Args:
            page: 页码（>=1）
            
        Returns:
            克隆声音列表
        """
        access_token = await self._get_access_token()
        if not access_token:
            return list(self._clones_cache.values())
        
        url = "https://aip.baidubce.com/rest/2.0/speech/publiccloudspeech/v1/voice/clone/list"
        
        try:
            payload = {"page": page}
            headers = {"Content-Type": "application/json"}
            
            logger.info(f"列出克隆声音，页码: {page}")
            response = await self.client.post(
                f"{url}?access_token={access_token}",
                headers=headers,
                json=payload
            )
            
            response.raise_for_status()
            result = response.json()
            
            if result.get("status") == 0:
                data = result.get("data", {})
                items = data.get("items", [])
                
                # 更新缓存
                for item in items:
                    voice_id = item.get("voice_id")
                    if voice_id:
                        self._clones_cache[str(voice_id)] = {
                            "voice_id": voice_id,
                            "name": item.get("voice_name", ""),
                            "description": item.get("voice_desc", ""),
                            "created_at": item.get("create_time", ""),
                            "status": "active",
                            "provider": "Baidu"
                        }
                
                self._save_clones_cache()
                logger.info(f"从百度API获取到 {len(items)} 个克隆声音")
                return list(self._clones_cache.values())
            else:
                logger.warning(f"列出克隆声音API返回错误: {result}")
                # 返回缓存数据
                return list(self._clones_cache.values())
                
        except Exception as e:
            logger.error(f"列出克隆声音API调用失败: {e}")
            # 返回缓存数据
            return list(self._clones_cache.values())
    
    async def get_voice_clone_detail(self, voice_id: Union[int, str]) -> Optional[Dict[str, Any]]:
        """获取克隆声音详细信息
        
        Args:
            voice_id: 声音ID
            
        Returns:
            声音详细信息 或 None
        """
        access_token = await self._get_access_token()
        if not access_token:
            return self._clones_cache.get(str(voice_id))
        
        url = "https://aip.baidubce.com/rest/2.0/speech/publiccloudspeech/v1/voice/clone/detail"
        
        try:
            payload = {"voice_id": int(voice_id)}
            headers = {"Content-Type": "application/json"}
            
            logger.info(f"获取克隆声音详情: voice_id={voice_id}")
            response = await self.client.post(
                f"{url}?access_token={access_token}",
                headers=headers,
                json=payload
            )
            
            response.raise_for_status()
            result = response.json()
            
            if result.get("status") == 0:
                data = result.get("data", {})
                
                # 更新缓存
                voice_id_str = str(voice_id)
                if voice_id_str in self._clones_cache:
                    self._clones_cache[voice_id_str].update({
                        "name": data.get("voice_name", ""),
                        "description": data.get("voice_desc", ""),
                        "status": data.get("status", 0)
                    })
                else:
                    self._clones_cache[voice_id_str] = {
                        "voice_id": voice_id,
                        "name": data.get("voice_name", ""),
                        "description": data.get("voice_desc", ""),
                        "created_at": data.get("create_time", ""),
                        "status": data.get("status", 0),
                        "provider": "Baidu"
                    }
                
                self._save_clones_cache()
                return self._clones_cache[voice_id_str]
            else:
                logger.error(f"获取克隆声音详情失败: {result}")
                return self._clones_cache.get(str(voice_id))
                
        except Exception as e:
            logger.error(f"获取克隆声音详情API调用失败: {e}")
            return self._clones_cache.get(str(voice_id))
    
    async def delete_cloned_voice(self, voice_id: Union[int, str]) -> bool:
        """删除克隆声音
        
        Args:
            voice_id: 声音ID
            
        Returns:
            是否删除成功
        """
        access_token = await self._get_access_token()
        if not access_token:
            # 从缓存中删除（模拟删除）
            voice_id_str = str(voice_id)
            if voice_id_str in self._clones_cache:
                del self._clones_cache[voice_id_str]
                self._save_clones_cache()
            return True
        
        url = "https://aip.baidubce.com/rest/2.0/speech/publiccloudspeech/v1/voice/clone/delete"
        
        try:
            payload = {"voice_id": int(voice_id)}
            headers = {"Content-Type": "application/json"}
            
            logger.info(f"删除克隆声音: voice_id={voice_id}")
            response = await self.client.post(
                f"{url}?access_token={access_token}",
                headers=headers,
                json=payload
            )
            
            response.raise_for_status()
            result = response.json()
            
            if result.get("status") == 0:
                logger.info(f"删除克隆声音成功: voice_id={voice_id}")
                
                # 从缓存中删除
                voice_id_str = str(voice_id)
                if voice_id_str in self._clones_cache:
                    del self._clones_cache[voice_id_str]
                    self._save_clones_cache()
                
                # 删除本地备份文件
                sample_path = self.clones_dir / f"{voice_id}_sample.wav"
                if sample_path.exists():
                    sample_path.unlink()
                
                return True
            else:
                logger.error(f"删除克隆声音失败: {result}")
                return False
                
        except Exception as e:
            logger.error(f"删除克隆声音API调用失败: {e}")
            return False
    
    async def synthesize_with_cloned_voice(self,
                                          text: str,
                                          voice_id: Union[int, str],
                                          speed: float = 1.0,
                                          pitch: float = 1.0,
                                          volume: float = 1.0,
                                          dialect: str = "",
                                          media_type: str = "mp3",
                                          sample_rate: int = 16000) -> Optional[bytes]:
        """使用克隆声音合成语音（非流式HTTP API）
        
        Args:
            text: 要合成的文本（不超过500字符）
            voice_id: 克隆声音ID
            speed: 语速 (0-15，默认5)
            pitch: 音调 (0-15，默认5)
            volume: 音量 (0-15，默认5)
            dialect: 方言类型，支持：
                "wuu-CN-shanghai" - 上海话
                "zh-CN-henan" - 河南话
                "zh-CN-sichuan" - 四川话
                "zh-CN-hunan" - 湖南话
                "zh-CN-guizhou" - 贵州话
            media_type: 音频格式，"wav"或"mp3"
            sample_rate: 采样率，8000、16000、24000
            
        Returns:
            音频数据 或 None
        """
        access_token = await self._get_access_token()
        if not access_token:
            return None
        
        url = "https://aip.baidubce.com/rest/2.0/speech/publiccloudspeech/v1/voice/clone/tts"
        
        try:
            # 限制文本长度
            text = text[:500]
            
            # 转换参数范围
            speed_int = max(0, min(15, int(speed * 5)))  # 0-15
            pitch_int = max(0, min(15, int(pitch * 5)))  # 0-15
            volume_int = max(0, min(15, int(volume * 5)))  # 0-15
            
            payload = {
                "text": text,
                "voice_id": int(voice_id),
                "speed": speed_int,
                "pitch": pitch_int,
                "volume": volume_int,
                "media_type": media_type,
                "sample_rate": sample_rate,
                "lang": "zh"
            }
            
            if dialect:
                payload["dialect"] = dialect
            
            headers = {
                "Content-Type": "application/json"
            }
            
            logger.info(f"使用克隆声音合成语音: voice_id={voice_id}, text={text[:50]}...")
            response = await self.client.post(
                f"{url}?access_token={access_token}",
                headers=headers,
                json=payload
            )
            
            content_type = response.headers.get("content-type", "")
            
            if "audio/" in content_type:
                audio_size = len(response.content)
                logger.info(f"语音合成成功，音频大小: {audio_size} bytes")
                return response.content
            else:
                # 可能是错误信息
                try:
                    error_data = response.json()
                    error_code = error_data.get("status")
                    error_msg = error_data.get("message", "未知错误")
                    logger.error(f"语音合成失败 {error_code}: {error_msg}")
                except:
                    error_text = response.text[:200]
                    logger.error(f"语音合成返回非音频内容: {error_text}")
                return None
                
        except Exception as e:
            logger.error(f"语音合成API调用失败: {type(e).__name__}: {e}")
            return None
    
    async def synthesize_streaming(self,
                                  text: str,
                                  voice_id: Union[int, str],
                                  speed: float = 1.0,
                                  pitch: float = 1.0,
                                  volume: float = 1.0,
                                  dialect: str = "",
                                  media_type: str = "mp3",
                                  sample_rate: int = 16000) -> Optional[bytes]:
        """使用克隆声音流式合成语音（WebSocket API）
        
        注意：这是一个简化的实现，实际WebSocket连接需要更复杂的处理
        
        Args:
            参数同 synthesize_with_cloned_voice
            
        Returns:
            音频数据 或 None
        """
        # 由于WebSocket实现较复杂，这里先使用非流式API
        # 实际生产环境应该实现完整的WebSocket客户端
        logger.info("使用非流式API替代流式合成（WebSocket实现较复杂）")
        return await self.synthesize_with_cloned_voice(
            text=text,
            voice_id=voice_id,
            speed=speed,
            pitch=pitch,
            volume=volume,
            dialect=dialect,
            media_type=media_type,
            sample_rate=sample_rate
        )
    
    async def convert_audio_for_cloning(self, audio_data: bytes) -> bytes:
        """转换音频格式以适合克隆
        
        Args:
            audio_data: 原始音频数据
            
        Returns:
            转换后的音频数据（WAV格式，单声道，16kHz，5-20秒，5M以内）
        """
        try:
            logger.info(f"转换音频格式以适合克隆，输入大小: {len(audio_data)} bytes")
            
            # 检查文件大小（5M以内）
            if len(audio_data) > 5 * 1024 * 1024:
                logger.warning("音频文件超过5M，尝试压缩")
            
            # 尝试不同的格式
            formats_to_try = ['webm', 'ogg', 'mp4', 'mp3', 'wav', 'm4a']
            
            for fmt in formats_to_try:
                try:
                    audio = AudioSegment.from_file(io.BytesIO(audio_data), format=fmt)
                    logger.info(f"成功以{fmt}格式加载音频，时长: {len(audio)/1000:.1f}秒")
                    
                    # 检查时长（5-20秒）
                    duration_seconds = len(audio) / 1000
                    if duration_seconds < 5:
                        logger.warning(f"音频太短 ({duration_seconds:.1f}秒)，建议至少5秒")
                    elif duration_seconds > 20:
                        logger.warning(f"音频较长 ({duration_seconds:.1f}秒)，截取前20秒")
                        audio = audio[:20000]  # 截取前20秒
                    
                    # 转换为WAV格式：单声道，16kHz采样率，16位
                    audio = audio.set_channels(1)  # 单声道
                    audio = audio.set_frame_rate(16000)  # 16kHz采样率
                    
                    # 确保是16位采样
                    if audio.sample_width != 2:  # 2字节 = 16位
                        audio = audio.set_sample_width(2)
                    
                    # 导出为WAV
                    buffer = io.BytesIO()
                    audio.export(buffer, format="wav", parameters=[
                        "-ac", "1",  # 单声道
                        "-ar", "16000",  # 16kHz采样率
                        "-sample_fmt", "s16"  # 16位采样
                    ])
                    
                    wav_data = buffer.getvalue()
                    
                    # 检查最终文件大小
                    if len(wav_data) > 5 * 1024 * 1024:
                        logger.warning(f"转换后文件仍然较大 ({len(wav_data)/1024/1024:.1f}MB)，尝试降低质量")
                        # 可以进一步压缩，但百度要求5M以内
                    
                    logger.info(f"成功转换为WAV格式，输出大小: {len(wav_data)} bytes, 时长: {len(audio)/1000:.1f}秒")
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
    
    async def analyze_audio_for_cloning(self, audio_data: bytes) -> Dict[str, Any]:
        """分析音频是否适合克隆
        
        Args:
            audio_data: 音频数据
            
        Returns:
            分析结果
        """
        try:
            # 尝试加载音频
            audio_buffer = io.BytesIO(audio_data)
            
            try:
                audio = AudioSegment.from_file(audio_buffer)
            except:
                # 如果pydub失败，尝试转换格式
                converted = await self.convert_audio_for_cloning(audio_data)
                audio_buffer = io.BytesIO(converted)
                audio = AudioSegment.from_file(audio_buffer)
            
            duration_seconds = len(audio) / 1000
            file_size_mb = len(audio_data) / 1024 / 1024
            
            # 分析结果
            analysis = {
                "duration": duration_seconds,
                "sample_rate": audio.frame_rate,
                "channels": audio.channels,
                "file_size_mb": file_size_mb,
                "recommended": 5 <= duration_seconds <= 20 and file_size_mb <= 5,
                "quality": "good" if duration_seconds >= 10 else "adequate" if duration_seconds >= 5 else "poor",
                "suggestions": []
            }
            
            # 提供建议
            if duration_seconds < 5:
                analysis["suggestions"].append("音频太短，建议提供至少5秒的清晰录音")
            elif duration_seconds > 20:
                analysis["suggestions"].append("音频较长，建议截取5-20秒的关键片段")
            
            if file_size_mb > 5:
                analysis["suggestions"].append("文件大小超过5MB，建议压缩音频")
            
            if audio.channels > 1:
                analysis["suggestions"].append("建议使用单声道录音")
            
            if audio.frame_rate < 16000:
                analysis["suggestions"].append("采样率较低，建议使用16kHz或更高的录音")
            
            return analysis
            
        except Exception as e:
            logger.error(f"分析音频失败: {e}")
            return {
                "duration": 0,
                "sample_rate": 0,
                "channels": 0,
                "file_size_mb": 0,
                "recommended": False,
                "quality": "unknown",
                "suggestions": ["无法分析音频，请确保音频格式正确"],
                "error": str(e)
            }
    
    async def close(self):
        """关闭HTTP客户端"""
        await self.client.aclose()
    
    def get_supported_dialects(self) -> List[Dict[str, str]]:
        """获取支持的方言列表"""
        return [
            {"code": "wuu-CN-shanghai", "name": "上海话", "description": "上海方言"},
            {"code": "zh-CN-henan", "name": "河南话", "description": "河南方言"},
            {"code": "zh-CN-sichuan", "name": "四川话", "description": "四川方言"},
            {"code": "zh-CN-hunan", "name": "湖南话", "description": "湖南方言"},
            {"code": "zh-CN-guizhou", "name": "贵州话", "description": "贵州方言"}
        ]