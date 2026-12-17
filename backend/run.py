#!/usr/bin/env python3
"""
AI Companion 启动脚本
"""

import subprocess
import sys
import os

def check_dependencies():
    """检查依赖"""
    print("检查依赖...")
    
    # 检查Python版本
    if sys.version_info < (3, 11):
        print("错误: 需要Python 3.11或更高版本")
        return False
    
    # 检查是否安装了uvicorn
    try:
        import uvicorn
        print("✓ uvicorn 已安装")
    except ImportError:
        print("正在安装uvicorn...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "uvicorn[standard]"])    
    # 检查是否安装了fastapi
    try:
        import fastapi
        print("✓ fastapi 已安装")
    except ImportError:
        print("正在安装fastapi...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "fastapi"])
    
    return True

def install_requirements():
    """安装requirements.txt中的依赖"""
    print("安装依赖包...")
    
    requirements_file = "requirements.txt"
    if os.path.exists(requirements_file):
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", requirements_file])
            print("✓ 依赖安装完成")
            return True
        except subprocess.CalledProcessError as e:
            print(f"✗ 依赖安装失败: {e}")
            return False
    else:
        print("✗ 未找到requirements.txt文件")
        return False

def setup_environment():
    """设置环境"""
    print("设置环境...")
    
    # 创建必要的目录
    directories = [
        "audio_cache",
        "chroma_db",
        "voice_samples",
        "logs"
    ]
    
    for directory in directories:
        if not os.path.exists(directory):
            os.makedirs(directory)
            print(f"✓ 创建目录: {directory}")
    
    # 检查.env文件
    if not os.path.exists(".env"):
        print("⚠ 未找到.env文件，创建示例配置...")
        if os.path.exists(".env.example"):
            import shutil
            shutil.copy(".env.example", ".env")
            print("✓ 已创建.env文件，请编辑配置")
        else:
            print("✗ 未找到.env.example文件")
    
    return True

def start_server():
    """启动服务器"""
    print("启动AI Companion服务器...")
    
    # 设置环境变量解决tokenizers多线程fork问题
    import os
    os.environ['TOKENIZERS_PARALLELISM'] = 'false'
    print("✓ 设置TOKENIZERS_PARALLELISM=false以解决多线程fork崩溃问题")
    
    try:
        import uvicorn
        from config import settings
        
        print(f"服务器地址: http://localhost:{settings.port}")
        print(f"API文档: http://localhost:{settings.port}/docs")
        print(f"CORS允许的源: {settings.cors_origins}")
        print("按 Ctrl+C 停止服务器")
        
        uvicorn.run(
            "main:app",
            host=os.getenv("BIND_HOST", "127.0.0.1"),
            port=settings.port,
            reload=settings.debug,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n服务器已停止")
    except Exception as e:
        print(f"启动服务器失败: {e}")
        return False
    
    return True

def main():
    """主函数"""
    print("=" * 50)
    print("AI Companion 启动器")
    print("=" * 50)
    
    # 切换到脚本所在目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    
    # 执行步骤
    steps = [
        ("检查依赖", check_dependencies),
        ("安装依赖包", install_requirements),
        ("设置环境", setup_environment),
        ("启动服务器", start_server)
    ]
    
    for step_name, step_func in steps:
        print(f"\n[{step_name}]")
        if not step_func():
            print(f"✗ {step_name}失败")
            sys.exit(1)
    
    print("\n✓ AI Companion 启动完成")

if __name__ == "__main__":
    main()