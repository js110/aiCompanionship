#!/usr/bin/env python3
"""检查声音1eaaae08的详细信息"""

import asyncio
import os
import sys
sys.path.append('.')

from services.noiz_voice_clone_service import NoizVoiceCloneService

async def check_voice():
    print("=== 检查声音 1eaaae08 ===")
    
    service = NoizVoiceCloneService()
    
    try:
        # 列出所有声音
        voices = await service.list_cloned_voices()
        print(f"总共有 {len(voices)} 个声音")
        
        # 查找1eaaae08
        target_voice = None
        for voice in voices:
            if voice.get('voice_id') == '1eaaae08':
                target_voice = voice
                break
        
        if target_voice:
            print(f"\n✅ 找到声音 1eaaae08:")
            for key, value in target_voice.items():
                print(f"   {key}: {value}")
            
            # 测试TTS
            print(f"\n测试TTS合成...")
            tts_result = await service.synthesize_with_cloned_voice(
                text="你好，这是使用1eaaae08声音的测试",
                voice_id='1eaaae08',
                speed=1.0
            )
            
            if tts_result:
                print(f"✅ TTS合成成功，音频大小: {len(tts_result)} bytes")
                
                # 保存测试音频
                import time
                filename = f"test_1eaaae08_{int(time.time())}.mp3"
                with open(filename, 'wb') as f:
                    f.write(tts_result)
                print(f"✅ 音频已保存到: {filename}")
            else:
                print("❌ TTS合成失败")
        else:
            print(f"\n❌ 未找到声音 1eaaae08")
            print("可用的声音:")
            for voice in voices:
                print(f"  - {voice.get('voice_id')}: {voice.get('name')}")
                
    except Exception as e:
        print(f"错误: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await service.close()

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    asyncio.run(check_voice())