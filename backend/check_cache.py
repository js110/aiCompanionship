#!/usr/bin/env python3
"""检查NOIZ声音缓存"""

import json
import os

def check_cache():
    cache_file = "./voice_clones/clones_cache.json"
    
    if os.path.exists(cache_file):
        print(f"=== 检查缓存文件: {cache_file} ===")
        with open(cache_file, 'r', encoding='utf-8') as f:
            cache = json.load(f)
        
        print(f"缓存中有 {len(cache)} 个声音:")
        for voice_id, voice_info in cache.items():
            print(f"\n声音ID: {voice_id}")
            for key, value in voice_info.items():
                print(f"  {key}: {value}")
    else:
        print(f"缓存文件不存在: {cache_file}")
        
        # 检查目录
        clones_dir = "./voice_clones"
        if os.path.exists(clones_dir):
            print(f"目录 {clones_dir} 中的文件:")
            for file in os.listdir(clones_dir):
                print(f"  - {file}")

if __name__ == "__main__":
    check_cache()