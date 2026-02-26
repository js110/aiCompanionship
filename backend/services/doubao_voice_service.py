"""
豆包语音服务（火山引擎语音合成）
基于WebSocket双向流式API实现
文档：https://www.volcengine.com/docs/6561/1257544
"""

import os
import json
import asyncio
import struct
import uuid
import logging
from typing import Optional, Dict, Any, List, Union, AsyncGenerator
from enum import IntEnum
import websockets
from websockets.client import WebSocketClientProtocol
import aiofiles
from pydub import AudioSegment
import io

logger = logging.getLogger(__name__)

class EventCode(IntEnum):
    """事件代码定义"""
    # Connect类事件
    START_CONNECTION = 1
    FINISH_CONNECTION = 2
    CONNECTION_STARTED = 50
    CONNECTION_FAILED = 51
    CONNECTION_FINISHED = 52
    
    # Session类事件
    START_SESSION = 100
    CANCEL_SESSION = 101
    FINISH_SESSION = 102
    SESSION_STARTED = 150
    SESSION_CANCELED = 151
    SESSION_FINISHED = 152
    SESSION_FAILED = 153
    
    # 数据类事件
    TASK_REQUEST = 200
    TTS_SENTENCE_START = 350
    TTS_SENTENCE_END = 351
    TTS_RESPONSE = 352

class MessageType(IntEnum):
    """消息类型定义"""
    FULL_CLIENT_REQUEST = 0b0001
    FULL_SERVER_RESPONSE = 0b1001
    AUDIO_ONLY_RESPONSE = 0b1011
    ERROR_INFORMATION = 0b1111

class SerializationMethod(IntEnum):
    """序列化方法"""
    RAW = 0b0000  # 二进制数据
    JSON = 0b0001  # JSON数据

class CompressionMethod(IntEnum):
    """压缩方法"""
    NONE = 0b0000
    GZIP = 0b0001

class DoubaoVoiceService:
    """豆包语音服务"""
    
    def __init__(self):
        self.app_id = os.getenv("DOUBAO_APP_ID")
        self.access_token = os.getenv("DOUBAO_ACCESS_TOKEN")
        self.resource_id = os.getenv("DOUBAO_RESOURCE_ID", "seed-tts-2.0")
        
        # WebSocket连接
        self.ws_url = "wss://openspeech.bytedance.com/api/v3/tts/bidirection"
        self.websocket: Optional[WebSocketClientProtocol] = None
        self.connection_id: Optional[str] = None
        self.session_id: Optional[str] = None
        
        # 音频缓存目录
        self.audio_cache_dir = "./audio_cache"
        os.makedirs(self.audio_cache_dir, exist_ok=True)
        
        # 连接状态
        self._connected = False
        self._session_active = False
        
    async def connect(self) -> bool:
        """建立WebSocket连接"""
        if self._connected and self.websocket:
            return True
        
        if not self.app_id or not self.access_token:
            logger.error("豆包语音API配置缺失: DOUBAO_APP_ID 或 DOUBAO_ACCESS_TOKEN")
            return False
        
        try:
            # 构建请求头
            headers = {
                "X-Api-App-Key": self.app_id,
                "X-Api-Access-Key": self.access_token,
                "X-Api-Resource-Id": self.resource_id,
                "X-Api-Connect-Id": str(uuid.uuid4()),
                "X-Control-Require-Usage-Tokens-Return": "text_words"
            }
            
            logger.info(f"连接豆包语音WebSocket: {self.ws_url}")
            self.websocket = await websockets.connect(
                self.ws_url,
                extra_headers=headers,
                ping_interval=30,
                ping_timeout=10
            )
            
            # 发送StartConnection
            await self._send_start_connection()
            
            # 等待ConnectionStarted
            response = await self._receive_response()
            if response.get("event") == EventCode.CONNECTION_STARTED:
                self.connection_id = response.get("connection_id")
                self._connected = True
                logger.info(f"豆包语音连接成功: connection_id={self.connection_id}")
                return True
            else:
                logger.error(f"连接失败: {response}")
                return False
                
        except Exception as e:
            logger.error(f"连接豆包语音失败: {type(e).__name__}: {e}")
            self._connected = False
            return False
    
    async def disconnect(self):
        """断开连接"""
        if self._connected and self.websocket:
            try:
                # 发送FinishConnection
                await self._send_finish_connection()
                await self.websocket.close()
                logger.info("豆包语音连接已断开")
            except Exception as e:
                logger.error(f"断开连接失败: {e}")
            finally:
                self.websocket = None
                self._connected = False
                self._session_active = False
    
    async def text_to_speech(self,
                            text: str,
                            speaker: str = "zh_female_cancan_mars_bigtts",
                            format: str = "mp3",
                            sample_rate: int = 24000,
                            speech_rate: int = 0,
                            loudness_rate: int = 0,
                            emotion: Optional[str] = None,
                            emotion_scale: int = 4) -> Optional[bytes]:
        """文本转语音
        
        Args:
            text: 要合成的文本
            speaker: 发音人ID
            format: 音频格式 (mp3, ogg_opus, pcm, wav)
            sample_rate: 采样率
            speech_rate: 语速 [-50, 100]
            loudness_rate: 音量 [-50, 100]
            emotion: 情感 (angry, happy, sad等)
            emotion_scale: 情感强度 [1, 5]
            
        Returns:
            音频数据 或 None
        """
        if not await self.connect():
            return None
        
        try:
            # 生成session_id
            self.session_id = str(uuid.uuid4())
            
            # 构建会话参数
            session_params = {
                "user": {
                    "uid": "ai_companion"
                },
                "event": EventCode.START_SESSION,
                "req_params": {
                    "text": text,
                    "speaker": speaker,
                    "audio_params": {
                        "format": format,
                        "sample_rate": sample_rate,
                        "speech_rate": speech_rate,
                        "loudness_rate": loudness_rate
                    }
                }
            }
            
            # 添加情感参数
            if emotion:
                session_params["req_params"]["audio_params"]["emotion"] = emotion
                session_params["req_params"]["audio_params"]["emotion_scale"] = emotion_scale
            
            # 发送StartSession
            await self._send_start_session(session_params)
            
            # 等待SessionStarted
            response = await self._receive_response()
            if response.get("event") != EventCode.SESSION_STARTED:
                logger.error(f"会话启动失败: {response}")
                return None
            
            self._session_active = True
            
            # 发送TaskRequest
            await self._send_task_request(text)
            
            # 发送FinishSession
            await self._send_finish_session()
            
            # 收集音频数据
            audio_chunks = []
            usage_data = None
            
            while True:
                response = await self._receive_response()
                event = response.get("event")
                
                if event == EventCode.TTS_RESPONSE:
                    # 音频数据
                    audio_data = response.get("data")
                    if audio_data:
                        audio_chunks.append(audio_data)
                
                elif event == EventCode.SESSION_FINISHED:
                    # 会话结束，包含用量数据
                    usage_data = response.get("usage")
                    break
                
                elif event == EventCode.SESSION_FAILED:
                    logger.error(f"会话失败: {response}")
                    return None
            
            # 拼接音频数据
            if audio_chunks:
                full_audio = b"".join(audio_chunks)
                
                # 记录用量
                if usage_data:
                    text_words = usage_data.get("text_words", 0)
                    logger.info(f"豆包语音合成完成: 文本字数={text_words}, 音频大小={len(full_audio)} bytes")
                
                return full_audio
            else:
                logger.error("未收到音频数据")
                return None
                
        except Exception as e:
            logger.error(f"豆包语音合成失败: {type(e).__name__}: {e}")
            return None
        finally:
            self._session_active = False
    
    async def text_to_speech_with_cloned_voice(self,
                                              text: str,
                                              cloned_speaker_id: str,
                                              format: str = "mp3",
                                              sample_rate: int = 24000,
                                              speech_rate: int = 0,
                                              loudness_rate: int = 0) -> Optional[bytes]:
        """使用克隆声音进行文本转语音
        
        Args:
            text: 要合成的文本
            cloned_speaker_id: 克隆声音的speaker ID
            format: 音频格式
            sample_rate: 采样率
            speech_rate: 语速
            loudness_rate: 音量
            
        Returns:
            音频数据 或 None
        """
        # 使用声音复刻资源ID
        original_resource_id = self.resource_id
        self.resource_id = "seed-icl-2.0"  # 声音复刻2.0
        
        try:
            audio_data = await self.text_to_speech(
                text=text,
                speaker=cloned_speaker_id,
                format=format,
                sample_rate=sample_rate,
                speech_rate=speech_rate,
                loudness_rate=loudness_rate
            )
            return audio_data
        finally:
            # 恢复原始资源ID
            self.resource_id = original_resource_id
    
    async def mix_voices_tts(self,
                            text: str,
                            speakers: List[Dict[str, Union[str, float]]],
                            format: str = "mp3",
                            sample_rate: int = 24000) -> Optional[bytes]:
        """混音语音合成
        
        Args:
            text: 要合成的文本
            speakers: 混音音色列表，每个元素包含:
                - source_speaker: 音色ID
                - mix_factor: 混音因子 (0-1, 总和必须为1)
            format: 音频格式
            sample_rate: 采样率
            
        Returns:
            音频数据 或 None
        """
        if not await self.connect():
            return None
        
        try:
            # 检查混音因子总和
            total_factor = sum(speaker.get("mix_factor", 0) for speaker in speakers)
            if abs(total_factor - 1.0) > 0.001:
                logger.error(f"混音因子总和必须为1，当前为{total_factor}")
                return None
            
            # 生成session_id
            self.session_id = str(uuid.uuid4())
            
            # 构建混音参数
            session_params = {
                "user": {
                    "uid": "ai_companion"
                },
                "event": EventCode.START_SESSION,
                "req_params": {
                    "text": text,
                    "speaker": "custom_mix_bigtts",  # 混音专用speaker
                    "audio_params": {
                        "format": format,
                        "sample_rate": sample_rate
                    },
                    "mix_speaker": {
                        "speakers": speakers
                    }
                }
            }
            
            # 发送StartSession
            await self._send_start_session(session_params)
            
            # 后续流程与普通TTS相同
            response = await self._receive_response()
            if response.get("event") != EventCode.SESSION_STARTED:
                logger.error(f"混音会话启动失败: {response}")
                return None
            
            self._session_active = True
            
            # 发送TaskRequest
            await self._send_task_request(text)
            
            # 发送FinishSession
            await self._send_finish_session()
            
            # 收集音频数据
            audio_chunks = []
            
            while True:
                response = await self._receive_response()
                event = response.get("event")
                
                if event == EventCode.TTS_RESPONSE:
                    audio_data = response.get("data")
                    if audio_data:
                        audio_chunks.append(audio_data)
                
                elif event == EventCode.SESSION_FINISHED:
                    break
                
                elif event == EventCode.SESSION_FAILED:
                    logger.error(f"混音会话失败: {response}")
                    return None
            
            # 拼接音频数据
            if audio_chunks:
                full_audio = b"".join(audio_chunks)
                logger.info(f"混音语音合成完成: 音频大小={len(full_audio)} bytes")
                return full_audio
            else:
                logger.error("未收到混音音频数据")
                return None
                
        except Exception as e:
            logger.error(f"混音语音合成失败: {type(e).__name__}: {e}")
            return None
        finally:
            self._session_active = False
    
    async def get_available_speakers(self) -> List[Dict[str, Any]]:
        """获取可用的发音人列表（模拟）
        
        注意：实际应该调用豆包语音的发音人列表API
        这里返回一些常见的发音人示例
        """
        speakers = [
            {
                "id": "zh_female_cancan_mars_bigtts",
                "name": "灿灿（女声）",
                "gender": "female",
                "language": "zh",
                "description": "标准中文女声，自然流畅"
            },
            {
                "id": "zh_male_ahu_conversation_wvae_bigtts",
                "name": "阿虎（男声）",
                "gender": "male",
                "language": "zh",
                "description": "标准中文男声，沉稳有力"
            },
            {
                "id": "zh_female_shuangkuaisisi_moon_bigtts",
                "name": "双双（女声）",
                "gender": "female",
                "language": "zh",
                "description": "甜美女声，适合情感表达"
            },
            {
                "id": "en_male_adam_convai_bigtts",
                "name": "Adam（男声）",
                "gender": "male",
                "language": "en",
                "description": "标准英语男声"
            },
            {
                "id": "en_female_sarah_convai_bigtts",
                "name": "Sarah（女声）",
                "gender": "female",
                "language": "en",
                "description": "标准英语女声"
            }
        ]
        
        return speakers
    
    # 私有方法：协议编解码
    def _encode_binary_frame(self,
                            message_type: MessageType,
                            serialization: SerializationMethod,
                            compression: CompressionMethod,
                            event_code: Optional[int] = None,
                            session_id: Optional[str] = None,
                            payload: Optional[bytes] = None) -> bytes:
        """编码二进制帧"""
        # Header (4 bytes)
        header = bytearray(4)
        
        # Byte 0: Protocol version (0b0001) + Header size (0b0001 for 4 bytes)
        header[0] = (0b0001 << 4) | 0b0001
        
        # Byte 1: Message type + flags
        flags = 0b0100 if event_code is not None else 0b0000  # 有event number
        header[1] = (message_type << 4) | flags
        
        # Byte 2: Serialization + Compression
        header[2] = (serialization << 4) | compression
        
        # Byte 3: Reserved
        header[3] = 0
        
        # 构建完整帧
        frame_parts = [bytes(header)]
        
        # 可选字段：event number
        if event_code is not None:
            frame_parts.append(struct.pack('>i', event_code))
        
        # 可选字段：session_id
        if session_id is not None:
            session_id_bytes = session_id.encode('utf-8')
            frame_parts.append(struct.pack('>I', len(session_id_bytes)))
            frame_parts.append(session_id_bytes)
        
        # Payload
        if payload is not None:
            frame_parts.append(struct.pack('>I', len(payload)))
            frame_parts.append(payload)
        
        return b''.join(frame_parts)
    
    def _decode_binary_frame(self, data: bytes) -> Dict[str, Any]:
        """解码二进制帧"""
        result = {}
        
        if len(data) < 4:
            return result
        
        # 解析Header
        header = data[0:4]
        
        # Byte 0: Protocol version和Header size
        protocol_version = (header[0] >> 4) & 0b1111
        header_size = header[0] & 0b1111
        
        # Byte 1: Message type和flags
        message_type = (header[1] >> 4) & 0b1111
        flags = header[1] & 0b1111
        has_event = (flags & 0b0100) != 0
        
        # Byte 2: Serialization和Compression
        serialization = (header[2] >> 4) & 0b1111
        compression = header[2] & 0b1111
        
        result.update({
            "protocol_version": protocol_version,
            "header_size": header_size,
            "message_type": message_type,
            "has_event": has_event,
            "serialization": serialization,
            "compression": compression
        })
        
        offset = 4
        
        # 解析event number
        if has_event and offset + 4 <= len(data):
            event_code = struct.unpack('>i', data[offset:offset+4])[0]
            result["event"] = event_code
            offset += 4
        
        # 解析session_id
        if offset + 4 <= len(data):
            session_id_len = struct.unpack('>I', data[offset:offset+4])[0]
            offset += 4
            
            if offset + session_id_len <= len(data):
                session_id = data[offset:offset+session_id_len].decode('utf-8')
                result["session_id"] = session_id
                offset += session_id_len
        
        # 解析payload
        if offset + 4 <= len(data):
            payload_len = struct.unpack('>I', data[offset:offset+4])[0]
            offset += 4
            
            if offset + payload_len <= len(data):
                payload = data[offset:offset+payload_len]
                
                # 根据序列化方法解析payload
                if serialization == SerializationMethod.JSON:
                    try:
                        payload_json = json.loads(payload.decode('utf-8'))
                        result.update(payload_json)
                    except:
                        result["raw_payload"] = payload
                else:
                    result["data"] = payload
        
        return result
    
    # 私有方法：发送协议帧
    async def _send_start_connection(self):
        """发送StartConnection帧"""
        frame = self._encode_binary_frame(
            message_type=MessageType.FULL_CLIENT_REQUEST,
            serialization=SerializationMethod.JSON,
            compression=CompressionMethod.NONE,
            event_code=EventCode.START_CONNECTION,
            payload=json.dumps({}).encode('utf-8')
        )
        await self.websocket.send(frame)
    
    async def _send_finish_connection(self):
        """发送FinishConnection帧"""
        frame = self._encode_binary_frame(
            message_type=MessageType.FULL_CLIENT_REQUEST,
            serialization=SerializationMethod.JSON,
            compression=CompressionMethod.NONE,
            event_code=EventCode.FINISH_CONNECTION,
            payload=json.dumps({}).encode('utf-8')
        )
        await self.websocket.send(frame)
    
    async def _send_start_session(self, session_params: Dict[str, Any]):
        """发送StartSession帧"""
        frame = self._encode_binary_frame(
            message_type=MessageType.FULL_CLIENT_REQUEST,
            serialization=SerializationMethod.JSON,
            compression=CompressionMethod.NONE,
            event_code=EventCode.START_SESSION,
            session_id=self.session_id,
            payload=json.dumps(session_params).encode('utf-8')
        )
        await self.websocket.send(frame)
    
    async def _send_finish_session(self):
        """发送FinishSession帧"""
        frame = self._encode_binary_frame(
            message_type=MessageType.FULL_CLIENT_REQUEST,
            serialization=SerializationMethod.JSON,
            compression=CompressionMethod.NONE,
            event_code=EventCode.FINISH_SESSION,
            session_id=self.session_id,
            payload=json.dumps({}).encode('utf-8')
        )
        await self.websocket.send(frame)
    
    async def _send_task_request(self, text: str):
        """发送TaskRequest帧"""
        task_params = {
            "text": text
        }
        frame = self._encode_binary_frame(
            message_type=MessageType.FULL_CLIENT_REQUEST,
            serialization=SerializationMethod.JSON,
            compression=CompressionMethod.NONE,
            event_code=EventCode.TASK_REQUEST,
            session_id=self.session_id,
            payload=json.dumps(task_params).encode('utf-8')
        )
        await self.websocket.send(frame)
    
    async def _receive_response(self) -> Dict[str, Any]:
        """接收响应帧"""
        if not self.websocket:
            return {}
        
        try:
            data = await self.websocket.recv()
            
            if isinstance(data, str):
                # 文本帧（错误信息）
                return {"error": data}
            else:
                # 二进制帧
                return self._decode_binary_frame(data)
                
        except Exception as e:
            logger.error(f"接收响应失败: {e}")
            return {}
    
    async def close(self):
        """关闭服务"""
        await self.disconnect()
    
    # 以下方法用于保持接口一致性，实际实现需要根据豆包语音API文档
    async def convert_audio_for_cloning(self, audio_data: bytes) -> bytes:
        """转换音频格式以适合克隆（模拟实现）
        
        注意：豆包语音API可能有特定的音频要求
        这里使用通用的音频转换逻辑
        """
        try:
            from pydub import AudioSegment
            import io
            
            # 尝试检测和转换音频格式
            audio = AudioSegment.from_file(io.BytesIO(audio_data))
            
            # 转换为单声道，16kHz采样率，16位深度
            audio = audio.set_channels(1)
            audio = audio.set_frame_rate(16000)
            audio = audio.set_sample_width(2)  # 16位
            
            # 导出为WAV格式
            buffer = io.BytesIO()
            audio.export(buffer, format="wav")
            
            return buffer.getvalue()
            
        except Exception as e:
            logger.error(f"转换音频格式失败: {e}")
            # 返回原始数据
            return audio_data
    
    async def analyze_audio_for_cloning(self, audio_data: bytes) -> Dict[str, Any]:
        """分析音频是否适合克隆（模拟实现）
        
        返回分析结果，包括是否推荐用于克隆
        """
        try:
            from pydub import AudioSegment
            import io
            
            audio = AudioSegment.from_file(io.BytesIO(audio_data))
            
            # 分析音频参数
            duration_ms = len(audio)
            sample_rate = audio.frame_rate
            channels = audio.channels
            sample_width = audio.sample_width
            
            # 检查是否满足基本要求
            recommended = (
                duration_ms >= 5000 and  # 至少5秒
                duration_ms <= 20000 and  # 最多20秒
                sample_rate >= 16000 and
                channels == 1 and
                sample_width == 2  # 16位
            )
            
            return {
                "duration_ms": duration_ms,
                "sample_rate": sample_rate,
                "channels": channels,
                "sample_width_bits": sample_width * 8,
                "recommended": recommended,
                "message": "音频分析完成" if recommended else "音频可能不适合克隆"
            }
            
        except Exception as e:
            logger.error(f"分析音频失败: {e}")
            return {
                "recommended": False,
                "message": f"音频分析失败: {str(e)}"
            }
    
    async def create_voice_clone(self,
                                audio_data: bytes,
                                voice_name: str,
                                description: str = "") -> Dict[str, Any]:
        """创建语音克隆（模拟实现）
        
        注意：豆包语音的声音复刻API需要特定的实现
        这里返回模拟数据
        """
        logger.info(f"创建豆包语音克隆: {voice_name}")
        
        # 模拟创建过程
        import time
        voice_id = f"doubao_clone_{int(time.time())}"
        
        return {
            "voice_id": voice_id,
            "name": voice_name,
            "description": description,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "active",
            "provider": "Doubao"
        }
    
    async def list_cloned_voices(self) -> List[Dict[str, Any]]:
        """列出克隆的声音（模拟实现）"""
        logger.info("列出豆包语音克隆声音")
        
        # 返回模拟数据
        return [
            {
                "voice_id": "doubao_clone_123",
                "name": "测试声音1",
                "description": "测试豆包语音克隆",
                "created_at": "2024-01-01 12:00:00",
                "status": "active",
                "provider": "Doubao"
            },
            {
                "voice_id": "doubao_clone_456",
                "name": "测试声音2",
                "description": "另一个测试声音",
                "created_at": "2024-01-02 12:00:00",
                "status": "active",
                "provider": "Doubao"
            }
        ]
    
    async def get_voice_clone_info(self, voice_id: str) -> Optional[Dict[str, Any]]:
        """获取语音克隆信息（模拟实现）"""
        logger.info(f"获取豆包语音克隆信息: {voice_id}")
        
        # 模拟数据
        voices = await self.list_cloned_voices()
        for voice in voices:
            if voice["voice_id"] == voice_id:
                return voice
        
        return None
    
    async def delete_cloned_voice(self, voice_id: str) -> bool:
        """删除语音克隆（模拟实现）"""
        logger.info(f"删除豆包语音克隆: {voice_id}")
        
        # 模拟删除成功
        return True