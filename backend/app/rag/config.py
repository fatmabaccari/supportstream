import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RagSettings:
    qdrant_url: str = os.getenv('QDRANT_URL', 'http://qdrant:6333')
    collection: str = os.getenv('QDRANT_COLLECTION', 'supportstream_knowledge')
    embedding_model: str = os.getenv(
        'EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2'
    )
    vector_size: int = int(os.getenv('EMBEDDING_DIM', '384'))
    top_k: int = int(os.getenv('RAG_TOP_K', '5'))
    min_score: float = float(os.getenv('RAG_MIN_SCORE', '0.38'))
    llm_base_url: str = os.getenv('LLM_BASE_URL', '')
    llm_api_key: str = os.getenv('LLM_API_KEY', '')
    llm_model: str = os.getenv('LLM_MODEL', '')
    llm_fallback_model: str = os.getenv('LLM_FALLBACK_MODEL', '')
    llm_reasoning_effort: str = os.getenv('LLM_REASONING_EFFORT', '')
    llm_timeout: float = float(os.getenv('LLM_TIMEOUT_SECONDS', '30'))
    knowledge_dir: Path = Path(os.getenv('KNOWLEDGE_DIR', 'knowledge'))


settings = RagSettings()