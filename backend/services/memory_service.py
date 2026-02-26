import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer
import uuid
from typing import List, Dict, Any, Optional
from models.schemas import MemoryItem, Message
from config import settings
import logging
import json

logger = logging.getLogger(__name__)

class MemoryService:
    def __init__(self):
        self.embedding_enabled = True
        try:
            self.embedding_model = SentenceTransformer(settings.embedding_model)
            logger.info(f"Embedding model loaded: {settings.embedding_model}")
        except Exception as e:
            logger.warning(f"Failed to load embedding model: {e}")
            logger.warning("Vector search will be disabled")
            self.embedding_enabled = False
            self.embedding_model = None
            
        self.chroma_client = chromadb.PersistentClient(
            path=settings.chroma_persist_directory,
            settings=ChromaSettings(anonymized_telemetry=False)
        )
        self.collection = self._get_or_create_collection()
        
    def _get_or_create_collection(self):
        """获取或创建向量数据库集合"""
        try:
            return self.chroma_client.get_collection("conversation_memories")
        except:
            return self.chroma_client.create_collection(
                name="conversation_memories",
                metadata={"hnsw:space": "cosine"}
            )
    
    def store_conversation(self, conversation_id: str, messages: List[Message]):
        """存储对话到记忆"""
        if not self.embedding_enabled or self.collection is None:
            # 如果向量搜索不可用，只记录日志
            logger.info(f"向量搜索不可用，跳过存储对话: {conversation_id}")
            return
            
        for message in messages:
            if message.role.value in ["user", "assistant"]:
                memory_id = str(uuid.uuid4())
                try:
                    embedding = self.embedding_model.encode(message.content).tolist()
                    
                    metadata = {
                        "conversation_id": conversation_id,
                        "role": message.role.value,
                        "timestamp": message.timestamp.isoformat(),
                        "content": message.content[:500]  # 存储部分内容用于显示
                    }
                    
                    self.collection.add(
                        documents=[message.content],
                        embeddings=[embedding],
                        metadatas=[metadata],
                        ids=[memory_id]
                    )
                    
                    logger.info(f"Stored memory: {memory_id} for conversation: {conversation_id}")
                except Exception as e:
                    logger.warning(f"存储记忆失败: {e}")
    
    def search_similar_memories(self, query: str, top_k: int = None) -> List[MemoryItem]:
        """搜索相似的记忆"""
        if not self.embedding_enabled or self.collection is None:
            logger.info("向量搜索不可用，返回空结果")
            return []
            
        if top_k is None:
            top_k = settings.vector_search_top_k
            
        try:
            query_embedding = self.embedding_model.encode(query).tolist()
            
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                include=["documents", "metadatas", "distances"]
            )
            
            memories = []
            if results["ids"] and results["ids"][0]:
                for i, memory_id in enumerate(results["ids"][0]):
                    memory = MemoryItem(
                        id=memory_id,
                        text=results["documents"][0][i],
                        embedding=results["embeddings"][0][i] if results.get("embeddings") else None,
                        metadata=results["metadatas"][0][i],
                        # timestamp从metadata中解析
                    )
                    memories.append(memory)
            return memories
        except Exception as e:
            logger.warning(f"搜索记忆失败: {e}")
            return []
                
        return memories
    
    def get_conversation_history(self, conversation_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """获取特定对话的历史记录"""
        results = self.collection.get(
            where={"conversation_id": conversation_id},
            limit=limit,
            include=["metadatas"]
        )
        
        history = []
        if results["metadatas"]:
            # 按时间排序
            sorted_items = sorted(
                zip(results["ids"], results["metadatas"]),
                key=lambda x: x[1].get("timestamp", ""),
                reverse=True
            )
            
            for memory_id, metadata in sorted_items[:limit]:
                history.append({
                    "id": memory_id,
                    "role": metadata.get("role", "unknown"),
                    "content": metadata.get("content", ""),
                    "timestamp": metadata.get("timestamp", "")
                })
                
        return history
    
    def clear_conversation_memories(self, conversation_id: str):
        """清除特定对话的记忆"""
        results = self.collection.get(
            where={"conversation_id": conversation_id},
            include=["metadatas"]
        )
        
        if results["ids"]:
            self.collection.delete(ids=results["ids"])
            logger.info(f"Cleared {len(results['ids'])} memories for conversation: {conversation_id}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取记忆统计信息"""
        count = self.collection.count()
        return {
            "total_memories": count,
            "collection_name": "conversation_memories",
            "embedding_model": settings.embedding_model
        }