#!/usr/bin/env python3
"""调试NOIZ API，查看具体错误信息"""

import asyncio
import os
import sys
import json
sys.path.append('.')

async def debug_noiz_api():
    print("=== 调试NOIZ API ===")
    
    # 检查环境变量
    api_key = os.getenv("NOIZ_API_KEY")
    print(f"1. API密钥: {api_key[:30]}...")
    
    # 直接测试API调用
    import httpx
    import base64
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        # 测试1: 列出声音
        print("\n2. 测试列出声音API...")
        endpoint = "https://noiz.ai/v1/voices"
        headers = {
            "Authorization": api_key,
            "Content-Type": "application/json"
        }
        
        try:
            response = await client.get(endpoint, headers=headers)
            print(f"   状态码: {response.status_code}")
            print(f"   响应头: {dict(response.headers)}")
            
            if response.status_code == 200:
                result = response.json()
                print(f"   ✅ 成功! 响应格式:")
                print(f"      code: {result.get('code')}")
                print(f"      message: {result.get('message')}")
                if 'data' in result:
                    data = result['data']
                    print(f"      data.total_count: {data.get('total_count')}")
                    voices = data.get('voices', [])
                    print(f"      找到 {len(voices)} 个声音")
                    for i, voice in enumerate(voices[:3]):
                        print(f"        [{i}] voice_id: {voice.get('voice_id')}, name: {voice.get('display_name')}")
            else:
                print(f"   ❌ 失败! 响应内容:")
                try:
                    error_data = response.json()
                    print(f"      {json.dumps(error_data, indent=2, ensure_ascii=False)}")
                except:
                    print(f"      {response.text[:500]}")
                    
        except Exception as e:
            print(f"   ❌ 请求异常: {type(e).__name__}: {e}")
        
        # 测试2: TTS合成
        print("\n3. 测试TTS合成API (使用1eaaae08)...")
        tts_endpoint = "https://noiz.ai/v1/text-to-speech"
        
        # 使用multipart/form-data
        files = {
            'text': (None, '你好，这是NOIZ AI测试'),
            'voice_id': (None, '1eaaae08'),
            'output_format': (None, 'mp3'),
            'speed': (None, '1.0')
        }
        
        try:
            tts_response = await client.post(
                tts_endpoint,
                headers={"Authorization": api_key},
                files=files
            )
            
            print(f"   状态码: {tts_response.status_code}")
            print(f"   Content-Type: {tts_response.headers.get('content-type')}")
            
            if tts_response.status_code == 200:
                content_type = tts_response.headers.get("content-type", "")
                if "audio/" in content_type:
                    print(f"   ✅ TTS成功! 音频大小: {len(tts_response.content)} bytes")
                else:
                    print(f"   ⚠️ 返回非音频内容:")
                    print(f"      {tts_response.text[:500]}")
            else:
                print(f"   ❌ TTS失败! 响应:")
                try:
                    error_data = tts_response.json()
                    print(f"      {json.dumps(error_data, indent=2, ensure_ascii=False)}")
                except:
                    print(f"      {tts_response.text[:500]}")
                    
        except Exception as e:
            print(f"   ❌ TTS请求异常: {type(e).__name__}: {e}")
        
        # 测试3: 获取声音详情
        print("\n4. 测试获取声音详情 (1eaaae08)...")
        voice_endpoint = "https://noiz.ai/v1/voices/1eaaae08"
        
        try:
            voice_response = await client.get(voice_endpoint, headers=headers)
            print(f"   状态码: {voice_response.status_code}")
            
            if voice_response.status_code == 200:
                result = voice_response.json()
                print(f"   ✅ 成功! 声音详情:")
                print(f"      code: {result.get('code')}")
                print(f"      message: {result.get('message')}")
                if 'data' in result:
                    data = result['data']
                    print(f"      voice_id: {data.get('voice_id')}")
                    print(f"      display_name: {data.get('display_name')}")
                    print(f"      voice_type: {data.get('voice_type')}")
                    print(f"      status: {data.get('status', 'unknown')}")
            else:
                print(f"   ❌ 失败! 响应:")
                try:
                    error_data = voice_response.json()
                    print(f"      {json.dumps(error_data, indent=2, ensure_ascii=False)}")
                except:
                    print(f"      {voice_response.text[:500]}")
                    
        except Exception as e:
            print(f"   ❌ 声音详情请求异常: {type(e).__name__}: {e}")
        
        print("\n=== 调试完成 ===")

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    asyncio.run(debug_noiz_api())