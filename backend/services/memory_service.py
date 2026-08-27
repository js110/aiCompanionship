import uuid
from typing import List, Dict, Any, Optional
from models.schemas import MemoryItem, Message
from config import settings
import logging

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    from sentence_transformers import SentenceTransformer
except ImportError:
    chromadb = None
    ChromaSettings = None
    SentenceTransformer = None

logger = logging.getLogger(__name__)

class MemoryService:
    def __init__(self):
        self.embedding_enabled = chromadb is not None and SentenceTransformer is not None
        self.embedding_model = None
        self.collection = None
        self._fallback_memories: List[MemoryItem] = []

        if not self.embedding_enabled:
            logger.warning("Vector dependencies are unavailable; using in-memory recall")
            return

        try:
            self.embedding_model = SentenceTransformer(settings.embedding_model)
            logger.info(f"Embedding model loaded: {settings.embedding_model}")
        except Exception as e:
            logger.warning(f"Failed to load embedding model: {e}")
            logger.warning("Vector search will be disabled")
            self.embedding_enabled = False
            self.embedding_model = None

        if not self.embedding_enabled:
            return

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
            for message in messages:
                if message.role.value in ["user", "assistant"]:
                    self._fallback_memories.append(MemoryItem(
                        id=str(uuid.uuid4()),
                        text=message.content,
                        metadata={
                            "conversation_id": conversation_id,
                            "role": message.role.value,
                            "timestamp": message.timestamp.isoformat(),
                            "content": message.content[:500],
                        },
                    ))
            max_items = settings.max_conversation_history * 10
            self._fallback_memories = self._fallback_memories[-max_items:]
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
    
    def search_similar_memories(
        self,
        query: str,
        top_k: int = None,
        conversation_id: Optional[str] = None,
    ) -> List[MemoryItem]:
        """搜索相似的记忆"""
        if not self.embedding_enabled or self.collection is None:
            candidates = [
                memory for memory in self._fallback_memories
                if not conversation_id or memory.metadata.get("conversation_id") == conversation_id
            ]
            query_terms = set(query.lower())
            return sorted(
                candidates,
                key=lambda memory: len(query_terms.intersection(set(memory.text.lower()))),
                reverse=True,
            )[:top_k or settings.vector_search_top_k]
            
        if top_k is None:
            top_k = settings.vector_search_top_k
            
        try:
            query_embedding = self.embedding_model.encode(query).tolist()
            
            query_args = {
                "query_embeddings": [query_embedding],
                "n_results": top_k,
                "include": ["documents", "metadatas", "distances"],
            }
            if conversation_id:
                query_args["where"] = {"conversation_id": conversation_id}

            results = self.collection.query(**query_args)
            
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
                
    def get_conversation_history(self, conversation_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """获取特定对话的历史记录"""
        if self.collection is None:
            candidates = [
                memory for memory in self._fallback_memories
                if memory.metadata.get("conversation_id") == conversation_id
            ]
            candidates.sort(key=lambda item: item.metadata.get("timestamp", ""), reverse=True)
            return [
                {
                    "id": memory.id,
                    "role": memory.metadata.get("role", "unknown"),
                    "content": memory.metadata.get("content", memory.text),
                    "timestamp": memory.metadata.get("timestamp", ""),
                }
                for memory in candidates[:limit]
            ]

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
        if self.collection is None:
            self._fallback_memories = [
                memory for memory in self._fallback_memories
                if memory.metadata.get("conversation_id") != conversation_id
            ]
            return

        results = self.collection.get(
            where={"conversation_id": conversation_id},
            include=["metadatas"]
        )
        
        if results["ids"]:
            self.collection.delete(ids=results["ids"])
            logger.info(f"Cleared {len(results['ids'])} memories for conversation: {conversation_id}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取记忆统计信息"""
        count = self.collection.count() if self.collection is not None else len(self._fallback_memories)
        return {
            "total_memories": count,
            "collection_name": "conversation_memories",
            "embedding_model": settings.embedding_model if self.embedding_enabled else None,
            "storage": "chroma" if self.collection is not None else "memory",
        }
