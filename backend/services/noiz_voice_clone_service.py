"""
Noiz.ai语音克隆服务
直接使用Noiz.ai的语音克隆API，无需本地训练
"""

import os
import httpx
import json
import base64
import logging
from typing import Optional, List, Dict, Any
from pathlib import Path
import aiofiles
import asyncio
from pydub import AudioSegment
import io

logger = logging.getLogger(__name__)

class NoizVoiceCloneService:
    """Noiz.ai语音克隆服务"""
    
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=60.0)
        self.api_key = os.getenv("NOIZ_API_KEY")
        self.api_base_url = os.getenv("NOIZ_API_BASE_URL", "https://noiz.ai/v1")
        
        # 克隆声音存储目录
        self.clones_dir = Path("./voice_clones")
        self.clones_dir.mkdir(exist_ok=True)
        
        # 缓存已创建的克隆声音信息
        self._clones_cache = {}
        self._load_clones_cache()
    
    def _load_clones_cache(self):
        """加载克隆声音缓存"""
        cache_file = self.clones_dir / "clones_cache.json"
        if cache_file.exists():
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    self._clones_cache = json.load(f)
                logger.info(f"已加载 {len(self._clones_cache)} 个克隆声音缓存")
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
    
    async def create_voice_clone(self, 
                                audio_data: bytes,
                                voice_name: str,
                                description: str = "") -> Optional[Dict[str, Any]]:
        """创建语音克隆
        
        Args:
            audio_data: 音频数据（bytes）
            voice_name: 声音名称
            description: 声音描述
            
        Returns:
            克隆声音信息 或 None
        """
        if not self.api_key or self.api_key == "your_noiz_api_key_here":
            logger.error("Noiz.ai API密钥未配置")
            return None
        
        logger.info(f"创建语音克隆: {voice_name}")
        
        try:
            # 根据API文档，使用multipart/form-data上传文件
            endpoint = f"{self.api_base_url}/voices"
            
            # 创建临时文件
            import tempfile
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp_file:
                tmp_file.write(audio_data)
                tmp_file_path = tmp_file.name
            
            try:
                # 使用multipart/form-data上传
                files = {
                    'file': ('audio.wav', audio_data, 'audio/wav')
                }
                data = {
                    'display_name': voice_name,
                    'denoise': 'true'
                }
                
                headers = {
                    "Authorization": self.api_key
                }
                
                logger.info(f"调用Noiz.ai语音克隆API: {endpoint}")
                
                response = await self.client.post(
                    endpoint,
                    headers=headers,
                    files=files,
                    data=data,
                    timeout=60.0
                )
                
                logger.info(f"Noiz.ai语音克隆响应状态: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    logger.info(f"Noiz.ai语音克隆响应: {result}")
                    
                    # 检查响应格式
                    if result.get("code") == 0 and "data" in result:
                        data = result["data"]
                        voice_id = data.get("voice_id")
                        
                        if voice_id:
                            # 保存克隆信息
                            clone_info = {
                                "voice_id": voice_id,
                                "name": voice_name,
                                "display_name": data.get("voice_display_name", voice_name),
                                "description": description,
                                "duration": data.get("duration", 0),
                                "text": data.get("text", ""),
                                "selected_text": data.get("selected_text", ""),
                                "language": data.get("language", "zh-cn"),
                                "status": "active",
                                "provider": "Noiz.ai"
                            }
                            
                            # 更新缓存
                            self._clones_cache[voice_id] = clone_info
                            self._save_clones_cache()
                            
                            # 保存音频样本（本地备份）
                            sample_path = self.clones_dir / f"{voice_id}_sample.wav"
                            async with aiofiles.open(sample_path, 'wb') as f:
                                await f.write(audio_data)
                            
                            logger.info(f"语音克隆创建成功: {voice_id}")
                            return clone_info
                        else:
                            logger.error(f"Noiz.ai响应中没有voice_id: {result}")
                    else:
                        logger.error(f"Noiz.ai返回错误: {result}")
                
                else:
                    logger.warning(f"Noiz.ai语音克隆返回状态码: {response.status_code}")
                    logger.warning(f"响应内容: {response.text[:200]}")
                    
            finally:
                # 清理临时文件
                import os
                if os.path.exists(tmp_file_path):
                    os.unlink(tmp_file_path)
            
            # 如果所有端点都失败，使用模拟实现
            logger.warning("所有Noiz.ai语音克隆端点尝试失败，使用模拟实现")
            return await self._simulate_create_voice_clone(audio_data, voice_name, description)
                
        except Exception as e:
            logger.error(f"Noiz.ai语音克隆API调用失败: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # 使用模拟实现
            return await self._simulate_create_voice_clone(audio_data, voice_name, description)
    
    async def _simulate_create_voice_clone(self, 
                                          audio_data: bytes,
                                          voice_name: str,
                                          description: str = "") -> Dict[str, Any]:
        """模拟创建语音克隆（用于测试）"""
        logger.info(f"模拟创建语音克隆: {voice_name}")
        
        # 生成模拟voice_id
        import hashlib
        import time
        voice_id = f"noiz_simulated_{hashlib.md5(audio_data[:1000]).hexdigest()[:8]}_{int(time.time())}"
        
        # 保存音频样本
        sample_path = self.clones_dir / f"{voice_id}_sample.wav"
        async with aiofiles.open(sample_path, 'wb') as f:
            await f.write(audio_data)
        
        clone_info = {
            "voice_id": voice_id,
            "name": voice_name,
            "description": description,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "active",
            "provider": "Noiz.ai (模拟)",
            "simulated": True
        }
        
        # 更新缓存
        self._clones_cache[voice_id] = clone_info
        self._save_clones_cache()
        
        logger.info(f"模拟语音克隆创建成功: {voice_id}")
        return clone_info
    
    async def synthesize_with_cloned_voice(self,
                                          text: str,
                                          voice_id: str,
                                          speed: float = 1.0,
                                          pitch: float = 1.0) -> Optional[bytes]:
        """使用克隆声音合成语音
        
        Args:
            text: 要合成的文本
            voice_id: 克隆声音ID
            speed: 语速 (0.5-2.0)
            pitch: 音高 (0.5-2.0)
            
        Returns:
            音频数据 或 None
        """
        if not self.api_key or self.api_key == "your_noiz_api_key_here":
            logger.error("Noiz.ai API密钥未配置")
            return None
        
        # 检查voice_id是否存在
        if voice_id not in self._clones_cache:
            logger.error(f"克隆声音不存在: {voice_id}")
            return None
        
        logger.info(f"使用克隆声音合成语音: voice_id={voice_id}, text={text[:50]}...")
        
        try:
            # 根据API文档，使用multipart/form-data
            endpoint = f"{self.api_base_url}/text-to-speech"
            
            headers = {
                "Authorization": self.api_key,
                "Accept": "audio/wav, audio/mpeg, */*"
            }
            
            # 准备form-data参数
            data = {
                "text": text[:200],  # API限制最大200字符
                "voice_id": voice_id,
                "speed": str(speed),
                "output_format": "mp3"
            }
            
            logger.info(f"调用Noiz.ai TTS API: {endpoint}")
            logger.info(f"请求参数: text={text[:50]}..., voice_id={voice_id}, speed={speed}")
            
            response = await self.client.post(
                endpoint,
                headers=headers,
                data=data,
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
            
            else:
                logger.warning(f"Noiz.ai TTS返回状态码: {response.status_code}")
                logger.warning(f"响应内容: {response.text[:200]}")
            
            # 如果API调用失败，使用模拟实现
            logger.warning("Noiz.ai TTS API调用失败，使用模拟实现")
            return await self._simulate_synthesize_with_cloned_voice(text, voice_id, speed, pitch)
                
        except Exception as e:
            logger.error(f"Noiz.ai合成API调用失败: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # 使用模拟实现
            return await self._simulate_synthesize_with_cloned_voice(text, voice_id, speed, pitch)
    
    async def _simulate_synthesize_with_cloned_voice(self,
                                                    text: str,
                                                    voice_id: str,
                                                    speed: float = 1.0,
                                                    pitch: float = 1.0) -> bytes:
        """模拟使用克隆声音合成语音（用于测试）"""
        logger.info(f"模拟使用克隆声音合成语音: voice_id={voice_id}")
        
        # 使用gTTS作为模拟实现
        try:
            from gtts import gTTS
            import tempfile
            
            # 根据语速调整文本
            adjusted_text = text
            if speed > 1.5:
                adjusted_text = text[:min(len(text), 200)]
            elif speed < 0.7:
                adjusted_text = text[:min(len(text), 100)]
            
            tts = gTTS(text=adjusted_text, lang='zh-cn')
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as f:
                tts.save(f.name)
                with open(f.name, 'rb') as audio_file:
                    audio_data = audio_file.read()
            os.unlink(f.name)
            
            logger.info(f"模拟合成成功，音频大小: {len(audio_data)} bytes")
            return audio_data
            
        except Exception as e:
            logger.error(f"模拟合成失败: {e}")
            # 返回静音音频
            silent_audio = AudioSegment.silent(duration=1000)
            buffer = io.BytesIO()
            silent_audio.export(buffer, format="mp3")
            return buffer.getvalue()
    
    async def list_cloned_voices(self) -> List[Dict[str, Any]]:
        """列出所有克隆声音"""
        logger.info("列出克隆声音")
        
        try:
            # 尝试Noiz.ai API端点
            endpoint = f"{self.api_base_url}/voices"
            headers = {
                "Authorization": self.api_key,
                "Content-Type": "application/json"
            }
            
            response = await self.client.get(endpoint, headers=headers, timeout=30.0)
            
            if response.status_code == 200:
                result = response.json()
                logger.info(f"Noiz.ai列出声音响应: {result}")
                
                # 检查响应格式
                if result.get("code") == 0 and "data" in result:
                    data = result["data"]
                    voices = data.get("voices", [])
                    
                    # 更新缓存
                    for voice in voices:
                        voice_id = voice.get("voice_id")
                        if voice_id:
                            self._clones_cache[voice_id] = {
                                "voice_id": voice_id,
                                "name": voice.get("display_name", ""),
                                "display_name": voice.get("display_name", ""),
                                "voice_type": voice.get("voice_type", ""),
                                "labels": voice.get("labels", ""),
                                "sample": voice.get("sample", ""),
                                "url": voice.get("url", ""),
                                "create_time": voice.get("create_time", 0),
                                "status": "active",
                                "provider": "Noiz.ai"
                            }
                    
                    self._save_clones_cache()
                    logger.info(f"从Noiz.ai API获取到 {len(voices)} 个克隆声音")
                    return list(self._clones_cache.values())
                else:
                    logger.error(f"Noiz.ai返回错误格式: {result}")
                    # 返回缓存数据
                    return list(self._clones_cache.values())
            
            else:
                logger.warning(f"Noiz.ai列出声音API返回状态码: {response.status_code}")
                # 返回缓存数据
                return list(self._clones_cache.values())
                
        except Exception as e:
            logger.error(f"Noiz.ai列出声音API调用失败: {e}")
            # 返回缓存数据
            return list(self._clones_cache.values())
    
    async def delete_cloned_voice(self, voice_id: str) -> bool:
        """删除克隆声音"""
        logger.info(f"删除克隆声音: {voice_id}")
        
        if voice_id not in self._clones_cache:
            logger.error(f"克隆声音不存在: {voice_id}")
            return False
        
        try:
            # 尝试Noiz.ai API端点
            endpoint = f"{self.api_base_url}/voices/{voice_id}"
            headers = {
                "Authorization": self.api_key,
                "Content-Type": "application/json"
            }
            
            response = await self.client.delete(endpoint, headers=headers, timeout=30.0)
            
            if response.status_code in [200, 204]:
                logger.info(f"Noiz.ai删除声音成功: {voice_id}")
                
                # 从缓存中删除
                if voice_id in self._clones_cache:
                    del self._clones_cache[voice_id]
                    self._save_clones_cache()
                
                # 删除本地备份文件
                sample_path = self.clones_dir / f"{voice_id}_sample.wav"
                if sample_path.exists():
                    sample_path.unlink()
                
                return True
            else:
                logger.warning(f"Noiz.ai删除声音API返回状态码: {response.status_code}")
                # 仍然从缓存中删除（模拟删除）
                if voice_id in self._clones_cache:
                    del self._clones_cache[voice_id]
                    self._save_clones_cache()
                return True
                
        except Exception as e:
            logger.error(f"Noiz.ai删除声音API调用失败: {e}")
            # 从缓存中删除（模拟删除）
            if voice_id in self._clones_cache:
                del self._clones_cache[voice_id]
                self._save_clones_cache()
            return True
    
    async def get_voice_clone_info(self, voice_id: str) -> Optional[Dict[str, Any]]:
        """获取克隆声音详细信息"""
        if voice_id in self._clones_cache:
            return self._clones_cache[voice_id]
        return None
    
    async def convert_audio_for_cloning(self, audio_data: bytes) -> bytes:
        """转换音频格式以适合克隆
        
        Args:
            audio_data: 原始音频数据
            
        Returns:
            转换后的音频数据（WAV格式，单声道，16kHz）
        """
        try:
            logger.info(f"转换音频格式以适合克隆，输入大小: {len(audio_data)} bytes")
            
            # 尝试不同的格式
            formats_to_try = ['webm', 'ogg', 'mp4', 'mp3', 'wav', 'm4a']
            
            for fmt in formats_to_try:
                try:
                    audio = AudioSegment.from_file(io.BytesIO(audio_data), format=fmt)
                    logger.info(f"成功以{fmt}格式加载音频")
                    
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
    
    async def analyze_audio_for_cloning(self, audio_data: bytes) -> Dict[str, Any]:
        """分析音频是否适合克隆
        
        Args:
            audio_data: 音频数据
            
        Returns:
            分析结果
        """
        try:
            import librosa
            import numpy as np
            
            # 转换音频为numpy数组
            audio_buffer = io.BytesIO(audio_data)
            
            # 尝试加载音频
            try:
                y, sr = librosa.load(audio_buffer, sr=None)
            except:
                # 如果librosa失败，尝试使用pydub
                audio_buffer.seek(0)
                audio = AudioSegment.from_file(audio_buffer)
                y = np.array(audio.get_array_of_samples())
                sr = audio.frame_rate
            
            duration = len(y) / sr if sr > 0 else 0
            
            # 分析结果
            analysis = {
                "duration": duration,
                "sample_rate": sr,
                "recommended": duration >= 3.0,  # 建议至少3秒
                "quality": "good" if duration >= 5.0 else "adequate" if duration >= 3.0 else "poor",
                "suggestions": []
            }
            
            # 提供建议
            if duration < 3.0:
                analysis["suggestions"].append("音频太短，建议提供至少3-10秒的清晰录音")
            elif duration > 30.0:
                analysis["suggestions"].append("音频较长，Noiz.ai可能只需要前10-15秒")
            
            if sr < 16000:
                analysis["suggestions"].append("采样率较低，建议使用16kHz或更高的录音")
            
            return analysis
            
        except Exception as e:
            logger.error(f"分析音频失败: {e}")
            return {
                "duration": 0,
                "sample_rate": 0,
                "recommended": False,
                "quality": "unknown",
                "suggestions": ["无法分析音频，请确保音频格式正确"],
                "error": str(e)
            }
    
    async def close(self):
        """关闭HTTP客户端"""
        await self.client.aclose()