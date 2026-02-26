#!/usr/bin/env python3
"""
简化的后端启动脚本
"""

import sys
import os
import uvicorn
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

# 数据模型
class MessageRole:
    user = "user"
    assistant = "assistant"
    system = "system"

class Message(BaseModel):
    id: str
    role: str
    content: str
    timestamp: datetime

class ConversationRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    voice_input: bool = False
    stream: bool = False

class ConversationResponse(BaseModel):
    message: Message
    conversation_id: str

class MemoryItem(BaseModel):
    id: str
    text: str
    metadata: dict

# 创建简单的应用
app = FastAPI(title="AI Companion API", version="1.0.0")

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 内存存储
conversations = {}
memories = {}

@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "AI Companion API"}

@app.get("/")
async def root():
    return {"message": "AI Companion API is running"}

@app.post("/conversation")
async def create_conversation(request: ConversationRequest):
    """处理对话请求"""
    conversation_id = request.conversation_id or str(uuid.uuid4())
    
    # 存储用户消息
    user_message = Message(
        id=str(uuid.uuid4()),
        role=MessageRole.user,
        content=request.message,
        timestamp=datetime.now()
    )
    
    # 生成AI回复
    ai_message = Message(
        id=str(uuid.uuid4()),
        role=MessageRole.assistant,
        content=f"你好！我收到了你的消息：'{request.message}'。这是一个简化版AI回复。",
        timestamp=datetime.now()
    )
    
    # 存储对话
    if conversation_id not in conversations:
        conversations[conversation_id] = []
    
    conversations[conversation_id].extend([user_message, ai_message])
    
    return ConversationResponse(
        message=ai_message,
        conversation_id=conversation_id
    )

@app.get("/memories/{conversation_id}")
async def get_memories(conversation_id: str):
    """获取对话记忆"""
    if conversation_id not in memories:
        memories[conversation_id] = []
    
    return {"memories": memories[conversation_id]}

@app.delete("/memories/{conversation_id}")
async def clear_memories(conversation_id: str):
    """清除对话记忆"""
    if conversation_id in memories:
        del memories[conversation_id]
    return {"message": "Memories cleared"}

@app.post("/tts")
async def text_to_speech(request: dict):
    """文本转语音（模拟）"""
    return {
        "audio_url": f"/audio/{uuid.uuid4()}.mp3",
        "duration": 2.5,
        "text": request.get("text", "")
    }

@app.post("/stt")
async def speech_to_text(file: bytes = None):
    """语音转文本（模拟）"""
    return {"text": "这是模拟的语音识别结果"}

@app.get("/statistics")
async def get_statistics():
    """获取统计信息"""
    return {
        "total_conversations": len(conversations),
        "total_messages": sum(len(msgs) for msgs in conversations.values()),
        "active_sessions": len(conversations)
    }

if __name__ == "__main__":
    print("Starting simplified AI Companion API...")
    print("Server will run on http://localhost:8000")
    print("Health check: http://localhost:8000/health")
    print("API docs: http://localhost:8000/docs")
    print("Press Ctrl+C to stop")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )