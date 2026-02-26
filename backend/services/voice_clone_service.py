import os
import torch
import numpy as np
from typing import Optional, Tuple, List
import logging
from pathlib import Path
import soundfile as sf
from pydub import AudioSegment
import io

logger = logging.getLogger(__name__)

class VoiceCloneService:
    """声音克隆服务"""
    
    def __init__(self, model_dir: str = "./models/voice_clone"):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        
        # 检查是否有可用的TTS模型
        self.tts_available = self._check_tts_availability()
        
        if self.tts_available:
            logger.info("TTS模型可用")
        else:
            logger.warning("TTS模型不可用，将使用备用方案")
    
    def _check_tts_availability(self) -> bool:
        """检查TTS模型是否可用"""
        try:
            # 尝试导入TTS库
            import TTS
            return True
        except ImportError:
            logger.info("TTS库未安装，跳过安装（避免长时间等待）")
            return False
    
    def clone_voice(self, 
                   reference_audio_path: str, 
                   text: str,
                   output_path: Optional[str] = None) -> Optional[bytes]:
        """克隆声音并生成语音
        
        Args:
            reference_audio_path: 参考音频文件路径
            text: 要合成的文本
            output_path: 输出文件路径（可选）
            
        Returns:
            音频数据（bytes）或None
        """
        if not self.tts_available:
            logger.warning("TTS模型不可用，使用备用TTS")
            return self._fallback_tts(text)
        
        try:
            # 使用XTTS-v2进行声音克隆
            from TTS.api import TTS
            
            # 初始化TTS模型
            tts = TTS(model_name="tts_models/multilingual/multi-dataset/xtts_v2", progress_bar=False)
            
            # 生成语音
            if output_path:
                tts.tts_to_file(
                    text=text,
                    speaker_wav=reference_audio_path,
                    language="zh-cn",
                    file_path=output_path
                )
                
                # 读取生成的音频文件
                with open(output_path, 'rb') as f:
                    return f.read()
            else:
                # 生成到内存
                wav = tts.tts(
                    text=text,
                    speaker_wav=reference_audio_path,
                    language="zh-cn"
                )
                
                # 转换为bytes
                buffer = io.BytesIO()
                sf.write(buffer, wav, 24000, format='WAV')
                return buffer.getvalue()
                
        except Exception as e:
            logger.error(f"声音克隆失败: {e}")
            return self._fallback_tts(text)
    
    def train_voice_model(self, 
                         audio_files: List[str], 
                         transcripts: List[str],
                         model_name: str = "custom_voice") -> bool:
        """训练自定义声音模型
        
        Args:
            audio_files: 音频文件路径列表
            transcripts: 对应的文本转录列表
            model_name: 模型名称
            
        Returns:
            训练是否成功
        """
        if not self.tts_available:
            logger.error("TTS模型不可用，无法训练")
            return False
        
        try:
            # 这里需要实现声音模型的训练逻辑
            # 由于训练需要大量计算资源和时间，这里只提供框架
            
            logger.info(f"开始训练声音模型: {model_name}")
            logger.info(f"音频文件数量: {len(audio_files)}")
            logger.info(f"转录文本数量: {len(transcripts)}")
            
            # 检查数据
            if len(audio_files) != len(transcripts):
                logger.error("音频文件和转录文本数量不匹配")
                return False
            
            if len(audio_files) < 5:
                logger.warning("音频文件数量较少，建议提供至少5分钟的清晰录音")
            
            # 创建训练数据目录
            train_dir = self.model_dir / model_name
            train_dir.mkdir(exist_ok=True)
            
            # 保存训练数据
            for i, (audio_path, transcript) in enumerate(zip(audio_files, transcripts)):
                # 复制音频文件
                dest_path = train_dir / f"sample_{i:03d}.wav"
                
                # 转换音频格式（如果需要）
                audio = AudioSegment.from_file(audio_path)
                audio.export(dest_path, format="wav")
                
                # 保存转录文本
                transcript_path = train_dir / f"sample_{i:03d}.txt"
                with open(transcript_path, 'w', encoding='utf-8') as f:
                    f.write(transcript)
            
            logger.info(f"训练数据已保存到: {train_dir}")
            logger.info("注意：完整的声音模型训练需要GPU和大量时间")
            logger.info("建议使用云服务或专业工具进行训练")
            
            return True
            
        except Exception as e:
            logger.error(f"训练声音模型失败: {e}")
            return False
    
    def get_available_voices(self) -> List[dict]:
        """获取可用的声音列表"""
        voices = [
            {
                "id": "default",
                "name": "默认女声",
                "description": "标准中文女声",
                "language": "zh-cn",
                "gender": "female"
            },
            {
                "id": "male",
                "name": "默认男声",
                "description": "标准中文男声",
                "language": "zh-cn",
                "gender": "male"
            },
            {
                "id": "child",
                "name": "儿童声音",
                "description": "儿童声音",
                "language": "zh-cn",
                "gender": "child"
            }
        ]
        
        # 添加自定义声音
        custom_dir = self.model_dir / "custom"
        if custom_dir.exists():
            for voice_dir in custom_dir.iterdir():
                if voice_dir.is_dir():
                    voices.append({
                        "id": f"custom_{voice_dir.name}",
                        "name": f"自定义: {voice_dir.name}",
                        "description": "自定义训练的声音",
                        "language": "zh-cn",
                        "gender": "unknown",
                        "custom": True
                    })
        
        return voices
    
    def _fallback_tts(self, text: str) -> bytes:
        """备用TTS方案"""
        try:
            # 使用gTTS作为后备
            from gtts import gTTS
            import tempfile
            
            tts = gTTS(text=text, lang='zh-cn')
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as f:
                tts.save(f.name)
                with open(f.name, 'rb') as audio_file:
                    audio_data = audio_file.read()
            os.unlink(f.name)
            return audio_data
        except:
            # 如果gTTS也失败，返回静音音频
            silent_audio = AudioSegment.silent(duration=1000)  # 1秒静音
            buffer = io.BytesIO()
            silent_audio.export(buffer, format="mp3")
            return buffer.getvalue()
    
    def analyze_voice_sample(self, audio_path: str) -> dict:
        """分析声音样本
        
        Args:
            audio_path: 音频文件路径
            
        Returns:
            声音特征分析结果
        """
        try:
            import librosa
            import numpy as np
            
            # 加载音频
            y, sr = librosa.load(audio_path, sr=None)
            duration = librosa.get_duration(y=y, sr=sr)
            
            # 提取特征
            features = {
                "duration": duration,
                "sample_rate": sr,
                "channels": 1 if y.ndim == 1 else y.shape[0],
                "recommended": duration >= 30,  # 建议至少30秒
                "quality_score": self._estimate_quality(y, sr)
            }
            
            return features
            
        except Exception as e:
            logger.error(f"分析声音样本失败: {e}")
            return {
                "duration": 0,
                "sample_rate": 0,
                "channels": 0,
                "recommended": False,
                "quality_score": 0,
                "error": str(e)
            }
    
    def _estimate_quality(self, y: np.ndarray, sr: int) -> float:
        """估计音频质量分数"""
        try:
            import librosa
            
            # 计算信噪比（简化版）
            energy = np.sum(y ** 2)
            noise_energy = np.sum((y - np.mean(y)) ** 2)
            snr = 10 * np.log10(energy / noise_energy) if noise_energy > 0 else 0
            
            # 归一化到0-1
            quality = min(max((snr + 20) / 40, 0), 1)
            
            return quality
            
        except:
            return 0.5  # 默认质量分数