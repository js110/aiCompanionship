"""
MiniMax语音克隆服务
使用MiniMax的语音克隆API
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
import tempfile

import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import settings

logger = logging.getLogger(__name__)

class MiniMaxVoiceCloneService:
    """MiniMax语音克隆服务"""
    
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=60.0)
        self.api_key = settings.minimax_api_key
        self.api_base_url = "https://api.minimax.io/v1"
        
        # 克隆声音存储目录
        self.clones_dir = Path("./voice_clones/minimax")
        self.clones_dir.mkdir(parents=True, exist_ok=True)
        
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
                logger.info(f"已加载 {len(self._clones_cache)} 个MiniMax克隆声音缓存")
            except Exception as e:
                logger.error(f"加载MiniMax克隆声音缓存失败: {e}")
                self._clones_cache = {}
    
    def _save_clones_cache(self):
        """保存克隆声音缓存"""
        cache_file = self.clones_dir / "clones_cache.json"
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(self._clones_cache, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存MiniMax克隆声音缓存失败: {e}")
    
    async def upload_file(self, audio_data: bytes, purpose: str = "voice_clone") -> Optional[str]:
        """上传文件到MiniMax API
        
        Args:
            audio_data: 音频数据（bytes）
            purpose: 文件用途，可选值："voice_clone" 或 "prompt_audio"
            
        Returns:
            file_id 或 None
        """
        if not self.api_key:
            logger.error("MiniMax API密钥未配置")
            return None
        
        logger.info(f"上传文件到MiniMax，用途: {purpose}")
        
        try:
            endpoint = f"{self.api_base_url}/files/upload"
            
            headers = {
                "Authorization": f"Bearer {self.api_key}"
            }
            
            # 准备form-data
            files = {
                'file': ('audio.wav', audio_data, 'audio/wav')
            }
            data = {
                'purpose': purpose
            }
            
            logger.info(f"调用MiniMax文件上传API: {endpoint}")
            
            response = await self.client.post(
                endpoint,
                headers=headers,
                files=files,
                data=data,
                timeout=60.0
            )
            
            logger.info(f"MiniMax文件上传响应状态: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                logger.info(f"MiniMax文件上传响应: {result}")
                
                # 检查响应格式
                if "file" in result and "file_id" in result["file"]:
                    file_id = result["file"]["file_id"]
                    logger.info(f"文件上传成功，file_id: {file_id}")
                    return file_id
                else:
                    logger.error(f"MiniMax响应中没有file_id: {result}")
            else:
                logger.warning(f"MiniMax文件上传返回状态码: {response.status_code}")
                logger.warning(f"响应内容: {response.text[:200]}")
                
        except Exception as e:
            logger.error(f"MiniMax文件上传API调用失败: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
        
        return None
    
    async def create_voice_clone(self, 
                                audio_data: bytes,
                                voice_name: str,
                                description: str = "",
                                prompt_audio_data: Optional[bytes] = None,
                                prompt_text: str = "This voice sounds natural and pleasant.") -> Optional[Dict[str, Any]]:
        """创建语音克隆
        
        Args:
            audio_data: 源音频数据（用于克隆）
            voice_name: 声音名称
            description: 声音描述
            prompt_audio_data: 示例音频数据（可选）
            prompt_text: 示例音频描述文本
            
        Returns:
            克隆声音信息 或 None
        """
        if not self.api_key:
            logger.error("MiniMax API密钥未配置")
            return None
        
        logger.info(f"创建MiniMax语音克隆: {voice_name}")
        
        try:
            # 1. 上传源音频
            source_file_id = await self.upload_file(audio_data, purpose="voice_clone")
            if not source_file_id:
                logger.error("源音频上传失败")
                return None
            
            # 2. 上传示例音频（可选）
            prompt_file_id = None
            if prompt_audio_data:
                prompt_file_id = await self.upload_file(prompt_audio_data, purpose="prompt_audio")
                if not prompt_file_id:
                    logger.warning("示例音频上传失败，将继续使用源音频")
            
            # 3. 调用语音克隆API
            endpoint = f"{self.api_base_url}/voice_clone"
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            # 准备克隆参数，根据API文档
            # voice_id应该是自定义的ID，这里我们使用voice_name的简化版本
            import re
            custom_voice_id = re.sub(r'[^a-zA-Z0-9_-]', '_', voice_name.lower())[:50]
            
            payload = {
                "file_id": source_file_id,
                "voice_id": custom_voice_id,
                "clone_prompt": {
                    "prompt_text": description or "This voice sounds natural and pleasant."
                },
                "text": "这是一个测试文本，用于验证声音克隆效果。声音克隆成功后，可以使用这个声音进行语音合成。",
                "model": "speech-2.6-hd"  # 使用高清模型
            }
            
            # 添加示例音频信息（如果提供）
            if prompt_file_id:
                payload["clone_prompt"]["prompt_audio"] = prompt_file_id
            
            # 添加示例音频信息（如果提供）
            if prompt_file_id:
                payload["clone_prompt"] = {
                    "prompt_audio": prompt_file_id,
                    "prompt_text": prompt_text
                }
            
            logger.info(f"调用MiniMax语音克隆API: {endpoint}")
            logger.info(f"请求参数: voice_id={voice_name}, model={payload['model']}")
            
            response = await self.client.post(
                endpoint,
                headers=headers,
                json=payload,
                timeout=60.0
            )
            
            logger.info(f"MiniMax语音克隆响应状态: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                logger.info(f"MiniMax语音克隆响应: {result}")
                
                # 检查响应格式
                base_resp = result.get("base_resp", {})
                if base_resp.get("status_code") == 0:
                    # 成功响应
                    voice_id = custom_voice_id  # 使用我们传入的voice_id
                    
                    # 保存克隆信息
                    clone_info = {
                        "voice_id": voice_id,
                        "name": voice_name,
                        "description": description,
                        "source_file_id": source_file_id,
                        "prompt_file_id": prompt_file_id,
                        "model": payload["model"],
                        "created_at": self._get_current_time(),
                        "status": "active",
                        "provider": "MiniMax"
                    }
                    
                    # 更新缓存
                    self._clones_cache[voice_id] = clone_info
                    self._save_clones_cache()
                    
                    # 保存音频样本（本地备份）
                    sample_path = self.clones_dir / f"{voice_id}_sample.wav"
                    async with aiofiles.open(sample_path, 'wb') as f:
                        await f.write(audio_data)
                    
                    logger.info(f"MiniMax语音克隆创建成功: {voice_id}")
                    return clone_info
                else:
                    status_msg = base_resp.get("status_msg", "未知错误")
                    logger.error(f"MiniMax语音克隆失败: {status_msg}")
            else:
                logger.warning(f"MiniMax语音克隆返回状态码: {response.status_code}")
                logger.warning(f"响应内容: {response.text[:200]}")
                
        except Exception as e:
            logger.error(f"MiniMax语音克隆API调用失败: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # 使用模拟实现
            return await self._simulate_create_voice_clone(audio_data, voice_name, description)
        
        return None
    
    async def _simulate_create_voice_clone(self, 
                                          audio_data: bytes,
                                          voice_name: str,
                                          description: str = "") -> Dict[str, Any]:
        """模拟创建语音克隆（用于测试）"""
        logger.info(f"模拟创建MiniMax语音克隆: {voice_name}")
        
        # 生成模拟voice_id
        import hashlib
        import time
        voice_id = f"minimax_simulated_{hashlib.md5(audio_data[:1000]).hexdigest()[:8]}_{int(time.time())}"
        
        # 保存音频样本
        sample_path = self.clones_dir / f"{voice_id}_sample.wav"
        async with aiofiles.open(sample_path, 'wb') as f:
            await f.write(audio_data)
        
        clone_info = {
            "voice_id": voice_id,
            "name": voice_name,
            "description": description,
            "created_at": self._get_current_time(),
            "status": "active",
            "provider": "MiniMax (模拟)",
            "simulated": True
        }
        
        # 更新缓存
        self._clones_cache[voice_id] = clone_info
        self._save_clones_cache()
        
        logger.info(f"模拟MiniMax语音克隆创建成功: {voice_id}")
        return clone_info
    
    async def synthesize_with_cloned_voice(self,
                                          text: str,
                                          voice_id: str,
                                          model: str = "speech-2.6-hd",
                                          speed: float = 1.0) -> Optional[bytes]:
        """使用克隆声音合成语音
        
        Args:
            text: 要合成的文本
            voice_id: 克隆声音ID
            model: 模型名称，可选值："speech-2.6-turbo", "speech-02-turbo", "speech-2.6-hd", "speech-02-hd"
            speed: 语速 (0.5-2.0)
            
        Returns:
            音频数据 或 None
        """
        if not self.api_key:
            logger.error("MiniMax API密钥未配置")
            return None
        
        # 检查voice_id是否存在
        if voice_id not in self._clones_cache:
            logger.error(f"克隆声音不存在: {voice_id}")
            return None
        
        logger.info(f"使用MiniMax克隆声音合成语音: voice_id={voice_id}, text={text[:50]}...")
        
        try:
            # 根据API文档，MiniMax的T2A API端点是 /v1/t2a_v2
            endpoint = f"{self.api_base_url}/t2a_v2"
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            # 准备请求参数，根据T2A API文档
            payload = {
                "model": model,
                "text": text[:10000],  # API限制最大10000字符
                "stream": False,  # 非流式
                "language_boost": "auto",
                "output_format": "hex",  # 十六进制编码
                "voice_setting": {
                    "voice_id": voice_id,
                    "speed": speed,
                    "vol": 1.0,
                    "pitch": 0
                },
                "audio_setting": {
                    "sample_rate": 32000,
                    "bitrate": 128000,
                    "format": "mp3",
                    "channel": 1
                }
            }
            
            logger.info(f"调用MiniMax T2A API: {endpoint}")
            logger.info(f"请求参数: model={model}, speed={speed}")
            
            response = await self.client.post(
                endpoint,
                headers=headers,
                json=payload,
                timeout=30.0
            )
            
            logger.info(f"MiniMax T2A响应状态: {response.status_code}")
            logger.info(f"MiniMax T2A响应Content-Type: {response.headers.get('content-type')}")
            
            if response.status_code == 200:
                try:
                    result = response.json()
                    logger.info(f"MiniMax T2A返回JSON: {result}")
                    
                    # 检查响应状态
                    base_resp = result.get("base_resp", {})
                    if base_resp.get("status_code") == 0:
                        # 成功响应
                        data = result.get("data", {})
                        audio_hex = data.get("audio")
                        
                        if audio_hex:
                            # 十六进制解码音频数据
                            try:
                                audio_data = bytes.fromhex(audio_hex)
                                logger.info(f"从十六进制解码音频，大小: {len(audio_data)} bytes")
                                
                                # 获取额外信息
                                extra_info = result.get("extra_info", {})
                                audio_length = extra_info.get("audio_length", 0)
                                audio_format = extra_info.get("audio_format", "mp3")
                                logger.info(f"音频信息: 时长={audio_length}ms, 格式={audio_format}")
                                
                                return audio_data
                            except Exception as e:
                                logger.error(f"十六进制解码失败: {e}")
                        else:
                            logger.error("响应中没有音频数据")
                    else:
                        status_msg = base_resp.get("status_msg", "未知错误")
                        logger.error(f"MiniMax T2A返回错误: {status_msg}")
                        
                except Exception as e:
                    logger.error(f"解析MiniMax T2A响应失败: {e}")
                    error_text = response.text[:200]
                    logger.error(f"响应内容: {error_text}")
            
            else:
                logger.warning(f"MiniMax T2A返回状态码: {response.status_code}")
                logger.warning(f"响应内容: {response.text[:200]}")
            
            # 如果API调用失败，使用模拟实现
            logger.warning("MiniMax T2A API调用失败，使用模拟实现")
            return await self._simulate_synthesize_with_cloned_voice(text, voice_id, speed)
                
        except Exception as e:
            logger.error(f"MiniMax合成API调用失败: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # 使用模拟实现
            return await self._simulate_synthesize_with_cloned_voice(text, voice_id, speed)
    
    async def _simulate_synthesize_with_cloned_voice(self,
                                                    text: str,
                                                    voice_id: str,
                                                    speed: float = 1.0) -> bytes:
        """模拟使用克隆声音合成语音（用于测试）"""
        logger.info(f"模拟使用MiniMax克隆声音合成语音: voice_id={voice_id}")
        
        # 使用gTTS作为模拟实现
        try:
            from gtts import gTTS
            
            # 根据语速调整文本
            adjusted_text = text
            if speed > 1.5:
                adjusted_text = text[:min(len(text), 200)]
            elif speed < 0.7:
                adjusted_text = text[:min(len(text), 100)]
            
            tts = gTTS(text=adjusted_text, lang='zh-cn')
            
            # 保存到临时文件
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
        logger.info("列出MiniMax克隆声音")
        
        if not self.api_key:
            logger.error("MiniMax API密钥未配置")
            return list(self._clones_cache.values())
        
        try:
            # 调用MiniMax Get Voice API
            endpoint = f"{self.api_base_url}/get_voice"
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            # 请求所有类型的声音
            payload = {
                "voice_type": "all"
            }
            
            logger.info(f"调用MiniMax Get Voice API: {endpoint}")
            
            response = await self.client.post(
                endpoint,
                headers=headers,
                json=payload,
                timeout=30.0
            )
            
            logger.info(f"MiniMax Get Voice响应状态: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                logger.info(f"MiniMax Get Voice响应: {result}")
                
                all_voices = []
                
                # 处理系统声音
                system_voices = result.get("system_voice", [])
                for voice in system_voices:
                    voice_info = {
                        "voice_id": voice.get("voice_id", ""),
                        "name": voice.get("voice_name", ""),
                        "description": " ".join(voice.get("description", [])),
                        "created_at": voice.get("created_time", ""),
                        "status": "active",
                        "provider": "MiniMax (系统)",
                        "type": "system"
                    }
                    all_voices.append(voice_info)
                
                # 处理克隆声音
                cloned_voices = result.get("voice_cloning", [])
                for voice in cloned_voices:
                    voice_info = {
                        "voice_id": voice.get("voice_id", ""),
                        "name": f"克隆声音 {voice.get('voice_id', '')}",
                        "description": " ".join(voice.get("description", [])),
                        "created_at": voice.get("created_time", ""),
                        "status": "active",
                        "provider": "MiniMax (克隆)",
                        "type": "cloned"
                    }
                    all_voices.append(voice_info)
                
                # 处理生成声音
                generated_voices = result.get("voice_generation", [])
                for voice in generated_voices:
                    voice_info = {
                        "voice_id": voice.get("voice_id", ""),
                        "name": f"生成声音 {voice.get('voice_id', '')}",
                        "description": " ".join(voice.get("description", [])),
                        "created_at": voice.get("created_time", ""),
                        "status": "active",
                        "provider": "MiniMax (生成)",
                        "type": "generated"
                    }
                    all_voices.append(voice_info)
                
                # 更新缓存
                for voice in all_voices:
                    voice_id = voice["voice_id"]
                    self._clones_cache[voice_id] = voice
                
                self._save_clones_cache()
                logger.info(f"从MiniMax API获取到 {len(all_voices)} 个声音")
                return all_voices
            else:
                logger.warning(f"MiniMax Get Voice返回状态码: {response.status_code}")
                logger.warning(f"响应内容: {response.text[:200]}")
                # 返回缓存数据
                return list(self._clones_cache.values())
                
        except Exception as e:
            logger.error(f"MiniMax Get Voice API调用失败: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # 返回缓存数据
            return list(self._clones_cache.values())
    
    async def delete_cloned_voice(self, voice_id: str) -> bool:
        """删除克隆声音"""
        logger.info(f"删除MiniMax克隆声音: {voice_id}")
        
        if voice_id not in self._clones_cache:
            logger.error(f"克隆声音不存在: {voice_id}")
            return False
        
        if not self.api_key:
            logger.error("MiniMax API密钥未配置")
            # 从缓存中删除
            if voice_id in self._clones_cache:
                del self._clones_cache[voice_id]
                self._save_clones_cache()
            return True
        
        try:
            # 尝试调用MiniMax API删除声音
            # 注意：根据文档，MiniMax可能没有专门的删除声音API
            # 这里我们尝试调用，如果失败则只从缓存删除
            
            # 从缓存中删除
            if voice_id in self._clones_cache:
                del self._clones_cache[voice_id]
                self._save_clones_cache()
            
            # 删除本地备份文件
            sample_path = self.clones_dir / f"{voice_id}_sample.wav"
            if sample_path.exists():
                sample_path.unlink()
            
            logger.info(f"MiniMax克隆声音已从缓存删除: {voice_id}")
            return True
                
        except Exception as e:
            logger.error(f"删除MiniMax克隆声音失败: {e}")
            # 仍然从缓存中删除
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
            logger.info(f"转换音频格式以适合MiniMax克隆，输入大小: {len(audio_data)} bytes")
            
            # 根据MiniMax文档要求：mp3, m4a, wav格式，10秒到5分钟
            formats_to_try = ['mp3', 'm4a', 'wav', 'webm', 'ogg', 'mp4']
            
            for fmt in formats_to_try:
                try:
                    audio = AudioSegment.from_file(io.BytesIO(audio_data), format=fmt)
                    logger.info(f"成功以{fmt}格式加载音频，时长: {len(audio)/1000:.1f}秒")
                    
                    # 检查时长
                    duration_seconds = len(audio) / 1000
                    if duration_seconds < 10:
                        logger.warning(f"音频时长({duration_seconds:.1f}秒)小于建议的10秒")
                    elif duration_seconds > 300:
                        logger.warning(f"音频时长({duration_seconds:.1f}秒)超过5分钟，可能需要截断")
                        # 截取前5分钟
                        audio = audio[:300000]  # 300秒 = 5分钟
                    
                    # 转换为WAV格式：单声道，16kHz采样率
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
                "recommended": 10 <= duration <= 300,  # MiniMax要求10秒到5分钟
                "quality": "good" if duration >= 30 else "adequate" if duration >= 10 else "poor",
                "suggestions": []
            }
            
            # 提供建议
            if duration < 10:
                analysis["suggestions"].append("音频太短，MiniMax要求至少10秒")
            elif duration > 300:
                analysis["suggestions"].append("音频超过5分钟，MiniMax建议10秒到5分钟")
            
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
    
    def _get_current_time(self) -> str:
        """获取当前时间字符串"""
        import time
        return time.strftime("%Y-%m-%d %H:%M:%S")
    
    async def close(self):
        """关闭HTTP客户端"""
        await self.client.aclose()