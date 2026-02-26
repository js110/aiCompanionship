#!/usr/bin/env python3
"""
创建示例训练数据
用于演示语音训练的数据格式
"""

import os
from pathlib import Path

def create_sample_data():
    """创建示例训练数据"""
    data_dir = Path("voice_samples/training")
    data_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"创建示例训练数据到: {data_dir}")
    
    # 示例数据
    samples = [
        {
            "text": "你好，我是AI陪伴助手，很高兴为你服务",
            "filename": "sample_001"
        },
        {
            "text": "今天天气不错，适合出去散步",
            "filename": "sample_002"
        },
        {
            "text": "人工智能正在改变我们的生活",
            "filename": "sample_003"
        },
        {
            "text": "学习新知识让人感到充实和快乐",
            "filename": "sample_004"
        },
        {
            "text": "科技的发展让沟通变得更加便捷",
            "filename": "sample_005"
        }
    ]
    
    # 创建转录文本文件
    for sample in samples:
        txt_file = data_dir / f"{sample['filename']}.txt"
        with open(txt_file, 'w', encoding='utf-8') as f:
            f.write(sample['text'])
        print(f"创建转录文件: {txt_file.name}")
    
    # 创建说明文件
    readme_file = data_dir / "README.txt"
    with open(readme_file, 'w', encoding='utf-8') as f:
        f.write("语音训练数据说明\n")
        f.write("=" * 40 + "\n\n")
        f.write("1. 文件格式:\n")
        f.write("   - 音频文件: .wav 或 .mp3 格式\n")
        f.write("   - 转录文件: .txt 格式，UTF-8编码\n")
        f.write("   - 文件名对应: sample_001.wav ↔ sample_001.txt\n\n")
        f.write("2. 音频要求:\n")
        f.write("   - 格式: WAV (16kHz, 单声道) 或 MP3\n")
        f.write("   - 时长: 每段10-60秒\n")
        f.write("   - 质量: 清晰人声，背景噪音小\n\n")
        f.write("3. 转录要求:\n")
        f.write("   - 准确对应音频内容\n")
        f.write("   - 使用普通话，标点正确\n")
        f.write("   - 纯文本，无特殊格式\n\n")
        f.write("4. 训练步骤:\n")
        f.write("   python train_voice.py\n")
        f.write("   选择选项3进行训练\n")
    
    print(f"\n创建说明文件: {readme_file.name}")
    
    # 创建占位音频文件（实际使用时需要替换为真实录音）
    placeholder_file = data_dir / "PLACEHOLDER_AUDIO.txt"
    with open(placeholder_file, 'w', encoding='utf-8') as f:
        f.write("音频文件占位说明\n")
        f.write("=" * 40 + "\n\n")
        f.write("这里应该有对应的音频文件 (.wav 或 .mp3):\n\n")
        for sample in samples:
            f.write(f"{sample['filename']}.wav  - 对应文本: {sample['text']}\n")
        f.write("\n\n如何获取音频文件:\n")
        f.write("1. 使用录音设备录制清晰的人声\n")
        f.write("2. 确保环境安静，背景噪音小\n")
        f.write("3. 使用Audacity等工具编辑音频\n")
        f.write("4. 导出为WAV格式 (16kHz, 单声道)\n")
        f.write("5. 将音频文件放在此目录，与.txt文件对应\n")
    
    print(f"创建占位说明: {placeholder_file.name}")
    
    print(f"\n✅ 示例数据创建完成!")
    print(f"\n下一步:")
    print(f"1. 录制音频文件，保存为 {data_dir}/sample_001.wav 等")
    print(f"2. 运行训练脚本: python train_voice.py")
    print(f"3. 选择选项3开始训练")

def check_requirements():
    """检查依赖"""
    print("检查依赖...")
    
    try:
        import soundfile
        print("✅ soundfile: 已安装")
    except ImportError:
        print("❌ soundfile: 未安装 (运行: pip install soundfile)")
    
    try:
        import librosa
        print("✅ librosa: 已安装")
    except ImportError:
        print("❌ librosa: 未安装 (运行: pip install librosa)")
    
    try:
        import pydub
        print("✅ pydub: 已安装")
    except ImportError:
        print("❌ pydub: 未安装 (运行: pip install pydub)")
    
    print("\n完整训练需要TTS库:")
    print("pip install TTS")

if __name__ == "__main__":
    print("=" * 60)
    print("创建语音训练示例数据")
    print("=" * 60)
    
    print("\n请选择操作:")
    print("1. 创建示例训练数据")
    print("2. 检查依赖")
    print("3. 退出")
    
    choice = input("\n请输入选择 (1-3): ").strip()
    
    if choice == "1":
        create_sample_data()
    elif choice == "2":
        check_requirements()
    elif choice == "3":
        print("退出")
    else:
        print("无效选择")
