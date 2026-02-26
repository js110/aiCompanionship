#!/usr/bin/env python3
"""
语音训练脚本
用于训练自定义声音模型
"""

import os
import sys
from pathlib import Path
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def prepare_training_data():
    """准备训练数据"""
    print("=" * 60)
    print("语音训练数据准备指南")
    print("=" * 60)
    
    print("\n1. 创建训练数据目录:")
    print("   mkdir -p voice_samples/training")
    
    print("\n2. 准备音频文件要求:")
    print("   - 格式: WAV (推荐) 或 MP3")
    print("   - 采样率: 16000Hz 或 22050Hz")
    print("   - 时长: 每段10-60秒")
    print("   - 数量: 至少5段，建议10-20段")
    print("   - 内容: 不同的文本，覆盖各种发音")
    
    print("\n3. 文件命名规范:")
    print("   sample_001.wav, sample_002.wav, ...")
    print("   sample_001.txt, sample_002.txt, ...")
    
    print("\n4. 转录文本要求:")
    print("   - 与音频文件一一对应")
    print("   - 纯文本，UTF-8编码")
    print("   - 准确对应音频内容")
    
    print("\n5. 示例目录结构:")
    print("   voice_samples/training/")
    print("   ├── sample_001.wav")
    print("   ├── sample_001.txt")
    print("   ├── sample_002.wav")
    print("   ├── sample_002.txt")
    print("   └── ...")
    
    return "voice_samples/training"

def check_training_data(data_dir):
    """检查训练数据"""
    data_path = Path(data_dir)
    
    if not data_path.exists():
        print(f"错误: 目录不存在: {data_dir}")
        return False
    
    # 查找音频文件
    audio_files = list(data_path.glob("*.wav")) + list(data_path.glob("*.mp3"))
    
    if not audio_files:
        print(f"错误: 在 {data_dir} 中未找到音频文件")
        print("支持的格式: .wav, .mp3")
        return False
    
    print(f"找到 {len(audio_files)} 个音频文件")
    
    # 检查转录文件
    transcripts = []
    for audio_file in audio_files:
        txt_file = audio_file.with_suffix('.txt')
        if txt_file.exists():
            transcripts.append(txt_file)
        else:
            print(f"警告: 音频文件 {audio_file.name} 缺少转录文本")
    
    if len(transcripts) < len(audio_files):
        print(f"警告: 只有 {len(transcripts)}/{len(audio_files)} 个音频文件有转录文本")
    
    return len(audio_files) >= 3  # 至少需要3个样本

def train_voice_model(data_dir, model_name="my_voice"):
    """训练声音模型"""
    try:
        # 导入语音克隆服务
        sys.path.insert(0, str(Path(__file__).parent))
        from services.voice_clone_service import VoiceCloneService
        
        print(f"\n开始训练声音模型: {model_name}")
        print(f"数据目录: {data_dir}")
        
        # 初始化服务
        vc = VoiceCloneService()
        
        # 准备数据
        data_path = Path(data_dir)
        audio_files = []
        transcripts = []
        
        # 收集音频文件和转录文本
        for audio_file in sorted(data_path.glob("*.wav")):
            txt_file = audio_file.with_suffix('.txt')
            if txt_file.exists():
                audio_files.append(str(audio_file))
                with open(txt_file, 'r', encoding='utf-8') as f:
                    transcripts.append(f.read().strip())
        
        for audio_file in sorted(data_path.glob("*.mp3")):
            txt_file = audio_file.with_suffix('.txt')
            if txt_file.exists():
                audio_files.append(str(audio_file))
                with open(txt_file, 'r', encoding='utf-8') as f:
                    transcripts.append(f.read().strip())
        
        print(f"找到 {len(audio_files)} 个有效训练样本")
        
        if len(audio_files) < 3:
            print("错误: 需要至少3个有效训练样本")
            return False
        
        # 显示样本信息
        print("\n训练样本:")
        for i, (audio, text) in enumerate(zip(audio_files[:5], transcripts[:5]), 1):
            print(f"  {i}. {Path(audio).name}: {text[:50]}...")
        if len(audio_files) > 5:
            print(f"  ... 还有 {len(audio_files) - 5} 个样本")
        
        # 分析音频质量
        print("\n分析音频质量...")
        for audio_file in audio_files[:3]:  # 分析前3个样本
            features = vc.analyze_voice_sample(audio_file)
            print(f"  {Path(audio_file).name}:")
            print(f"    时长: {features.get('duration', 0):.1f}秒")
            print(f"    采样率: {features.get('sample_rate', 0)}Hz")
            print(f"    质量分数: {features.get('quality_score', 0):.2f}")
            if features.get('recommended'):
                print("    ✓ 推荐用于训练")
            else:
                print("    ⚠ 时长较短，建议提供更长录音")
        
        # 开始训练
        print(f"\n开始训练模型 '{model_name}'...")
        print("注意: 完整的声音模型训练需要GPU和大量时间")
        print("这里使用的是简化训练，保存训练数据供后续使用")
        
        success = vc.train_voice_model(audio_files, transcripts, model_name)
        
        if success:
            print(f"\n✅ 训练数据准备完成!")
            print(f"模型名称: {model_name}")
            print(f"训练数据已保存到: models/voice_clone/{model_name}/")
            print("\n下一步:")
            print("1. 安装TTS库以获得完整功能: pip install TTS")
            print("2. 使用训练好的模型:")
            print("   from services.voice_clone_service import VoiceCloneService")
            print("   vc = VoiceCloneService()")
            print("   audio = vc.clone_voice('参考音频.wav', '要合成的文本')")
            return True
        else:
            print("\n❌ 训练失败")
            return False
            
    except Exception as e:
        print(f"\n❌ 训练过程中出现错误: {e}")
        import traceback
        traceback.print_exc()
        return False

def quick_test():
    """快速测试现有功能"""
    print("\n" + "=" * 60)
    print("快速功能测试")
    print("=" * 60)
    
    try:
        sys.path.insert(0, str(Path(__file__).parent))
        from services.voice_clone_service import VoiceCloneService
        
        vc = VoiceCloneService()
        
        print("\n1. 检查语音克隆服务:")
        print(f"   TTS模型可用: {vc.tts_available}")
        
        print("\n2. 可用声音列表:")
        voices = vc.get_available_voices()
        for voice in voices[:5]:  # 显示前5个
            print(f"   - {voice['name']} ({voice['id']})")
        if len(voices) > 5:
            print(f"   ... 还有 {len(voices) - 5} 个声音")
        
        print("\n3. 检查自定义声音:")
        custom_dir = Path("./models/voice_clone/custom")
        if custom_dir.exists():
            custom_voices = [d.name for d in custom_dir.iterdir() if d.is_dir()]
            if custom_voices:
                print("   找到自定义声音:")
                for voice in custom_voices:
                    print(f"   - {voice}")
            else:
                print("   暂无自定义声音")
        else:
            print("   自定义声音目录不存在")
        
        print("\n✅ 语音克隆服务运行正常")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        return False

def main():
    """主函数"""
    print("=" * 60)
    print("AI Companion - 语音训练工具")
    print("=" * 60)
    
    print("\n请选择操作:")
    print("1. 显示训练数据准备指南")
    print("2. 检查现有训练数据")
    print("3. 训练新的声音模型")
    print("4. 快速功能测试")
    print("5. 退出")
    
    choice = input("\n请输入选择 (1-5): ").strip()
    
    if choice == "1":
        prepare_training_data()
        
    elif choice == "2":
        data_dir = input("请输入训练数据目录路径 (默认: voice_samples/training): ").strip()
        if not data_dir:
            data_dir = "voice_samples/training"
        
        if check_training_data(data_dir):
            print("\n✅ 训练数据检查通过")
        else:
            print("\n❌ 训练数据不完整")
    
    elif choice == "3":
        data_dir = input("请输入训练数据目录路径 (默认: voice_samples/training): ").strip()
        if not data_dir:
            data_dir = "voice_samples/training"
        
        model_name = input("请输入模型名称 (默认: my_voice): ").strip()
        if not model_name:
            model_name = "my_voice"
        
        # 检查数据
        if not check_training_data(data_dir):
            print("请先准备完整的训练数据")
            return
        
        # 确认
        confirm = input(f"\n确认开始训练模型 '{model_name}'? (y/n): ").strip().lower()
        if confirm == 'y':
            train_voice_model(data_dir, model_name)
        else:
            print("训练已取消")
    
    elif choice == "4":
        quick_test()
    
    elif choice == "5":
        print("退出")
        return
    
    else:
        print("无效选择")

if __name__ == "__main__":
    main()