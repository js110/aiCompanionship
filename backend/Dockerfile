FROM python:3.11-slim

WORKDIR /app
ENV BIND_HOST=0.0.0.0

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 创建必要的目录
RUN mkdir -p audio_cache chroma_db voice_samples models logs

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["python", "run.py"]