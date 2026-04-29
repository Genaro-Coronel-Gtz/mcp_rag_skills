#!/usr/bin/env python3
import os
import sys
import hashlib
import json
from typing import List, Dict, Any 
import numpy as np

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct, Filter, 
    FieldCondition, MatchValue, MatchAny, 
    TextIndexParams, TextIndexType, TokenizerType
)
from flashrank import Ranker, RerankRequest
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Configuración desde variables de entorno del MCP
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
MAX_RESULTS = int(os.getenv("MAX_RESULTS", "5"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "600"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
LOCAL_MODELS_DIR = os.getenv("LOCAL_MODELS_DIR", os.path.expanduser(".antflow/local_models"))
PROJECT_HASH = os.getenv("PROJECT_HASH", "RAG_MCP")

# Constantes hardcodeadas
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
RANKER_MODEL = "ms-marco-MiniLM-L-12-v2"


def ensure_antflow_directories():
    """Asegura que existan los directorios necesarios para los modelos locales"""
    os.makedirs(LOCAL_MODELS_DIR, exist_ok=True)


def sanitize_for_json(obj):
    """Convierte tipos NumPy a tipos nativos de Python para serialización JSON."""
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_for_json(i) for i in obj]
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


def load_transformer_model(model_id):
    import os
    from contextlib import redirect_stdout, redirect_stderr
    from io import StringIO

    os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '0'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'

    from sentence_transformers import SentenceTransformer
    from huggingface_hub import snapshot_download
    import torch
    import transformers

    transformers.logging.set_verbosity_error()
    transformers.logging.disable_progress_bar()

    ensure_antflow_directories()

    model_name_flat = model_id.split('/')[-1]
    base_path = os.path.join(LOCAL_MODELS_DIR, model_name_flat)

    if not os.path.exists(base_path):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            snapshot_download(
                repo_id=model_id,
                local_dir=base_path,
                ignore_patterns=["*.onnx", "*.ot", "*.h5", "openvino*", "*.msgpack"],
                resume_download=True,
            )

    device = "cpu"
    if torch.backends.mps.is_available():
        device = "mps"
    elif torch.cuda.is_available():
        device = "cuda"

    if os.path.exists(os.path.join(base_path, "config.json")):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return SentenceTransformer(base_path, device=device)
    else:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return SentenceTransformer(model_id, device=device)


def load_ranker_model(model_id):
    import os
    from contextlib import redirect_stdout, redirect_stderr
    from io import StringIO

    os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'

    from flashrank import Ranker

    ensure_antflow_directories()

    model_name_flat = model_id.split('/')[-1]
    cache_dir = os.path.join(LOCAL_MODELS_DIR, f"flashrank_{model_name_flat}")

    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            ranker = Ranker(model_name=model_id, cache_dir=cache_dir)
        return ranker
    except Exception as e:
        raise RuntimeError(f"Error downloading ranker: {e}") from e


class SkillManager:
    def __init__(self):
        self.enabled = True
        self.project_hash = PROJECT_HASH
        self.collection_name = f"{self.project_hash}_skills"

        try:
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.q_client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT, prefer_grpc=False, check_compatibility=False)
        except Exception as e:
            print(f"Error connecting to Qdrant: {e}", file=sys.stderr)
            self.q_client = None

        self.embedding_model = None
        self.ranker = None
        self._models_loaded = False

        self.text_splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

        if self.q_client:
            self._init_collection()

    # En SkillManager.py — agregar esta función utilitaria al inicio del archivo



    def _load_models_if_needed(self):
        """Carga los modelos de forma lazy cuando se necesitan por primera vez."""
        if self._models_loaded:
            return

        try:
            #print("Loading embedding model...", file=sys.stderr)
            self.embedding_model = load_transformer_model(EMBEDDING_MODEL)

            try:
                #print("Loading ranker model...", file=sys.stderr)
                self.ranker = load_ranker_model(RANKER_MODEL)
                #print("Models loaded successfully", file=sys.stderr)
            except Exception as e:
                print(f"Warning loading ranker: {e}", file=sys.stderr)
                self.ranker = None

            self._models_loaded = True

        except Exception as e:
            print(f"Error loading models: {e}", file=sys.stderr)
            self.embedding_model = None
            self.ranker = None
            self._models_loaded = False

    def _init_collection(self):
        try:
            cols = self.q_client.get_collections().collections
            if not any(c.name == self.collection_name for c in cols):
                self.q_client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=384, distance=Distance.COSINE),
                )
                self.q_client.create_payload_index(
                    collection_name=self.collection_name,
                    field_name="text",
                    field_schema=TextIndexParams(
                        type=TextIndexType.TEXT,
                        tokenizer=TokenizerType.MULTILINGUAL,
                        lowercase=True,
                    )
                )
        except Exception as e:
            print(f"Error init collection: {e}", file=sys.stderr)

    def skill_ingest(self, file_path: str, skill_name: str) -> Dict[str, Any]:
        if not self.enabled:
            return {"success": False, "error": "Skills disabled"}
        if not os.path.exists(file_path):
            return {"success": False, "error": "File not found"}

        self._load_models_if_needed()
        if not self.embedding_model:
            return {"success": False, "error": "Embedding model not available"}

        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        chunks = self.text_splitter.split_text(content)
        points = []

        for i, chunk in enumerate(chunks):
            v = self.embedding_model.encode(chunk, show_progress_bar=False).tolist()
            p_id = int(hashlib.md5(f"{skill_name}_{i}".encode()).hexdigest(), 16) % (2**32)
            points.append(PointStruct(
                id=p_id, vector=v,
                payload={"text": chunk, "skill_id": skill_name, "enabled": True}
            ))

        self.q_client.upsert(collection_name=self.collection_name, points=points)
        return {"success": True}

    def skill_ingest_text(self, content: str, skill_name: str) -> Dict[str, Any]:
        """Agrega un skill directamente desde texto (sin archivo)."""
        if not self.enabled:
            return {"success": False, "error": "Skills disabled"}

        self._load_models_if_needed()
        if not self.embedding_model:
            return {"success": False, "error": "Embedding model not available"}

        chunks = self.text_splitter.split_text(content)
        points = []

        for i, chunk in enumerate(chunks):
            v = self.embedding_model.encode(chunk, show_progress_bar=False).tolist()
            p_id = int(hashlib.md5(f"{skill_name}_{i}".encode()).hexdigest(), 16) % (2**32)
            points.append(PointStruct(
                id=p_id, vector=v,
                payload={"text": chunk, "skill_id": skill_name, "enabled": True}
            ))

        self.q_client.upsert(collection_name=self.collection_name, points=points)
        return {"success": True}

    def search_skills(self, query: str, active_skills_ids: List[str], top_k: int = 5) -> List[Dict[str, Any]]:
        print(f"SKILL DEBUG: search_skills called with query='{query}', active_skills={active_skills_ids}, top_k={top_k}", file=sys.stderr)
        print(f"SKILL DEBUG: enabled={self.enabled}, embedding_model={self.embedding_model is not None}", file=sys.stderr)
        
        if not self.enabled:
            print("SKILL DEBUG: Returning empty - not enabled", file=sys.stderr)
            return []

        self._load_models_if_needed()
        if not self.embedding_model:
            print("SKILL DEBUG: Returning empty - no embedding model", file=sys.stderr)
            return []

        try:
            v = self.embedding_model.encode(query, show_progress_bar=False).tolist()
            print(f"SKILL DEBUG: Query vector length={len(v)}", file=sys.stderr)
            print(f"SKILL DEBUG: Collection name={self.collection_name}", file=sys.stderr)
            
            hits = self.q_client.query_points(
                collection_name=self.collection_name,
                query=v,
                query_filter=Filter(
                    must=[
                        FieldCondition(key="enabled", match=MatchValue(value=True)),
                        FieldCondition(key="skill_id", match=MatchAny(any=active_skills_ids))
                    ]
                ),
                limit=top_k * 3,
                with_payload=True
            ).points

            print(f"SKILL DEBUG: Found {len(hits)} hits from Qdrant", file=sys.stderr)
            if not hits:
                print("SKILL DEBUG: No hits found, returning empty", file=sys.stderr)
                return []

            if not self.ranker:
                return sanitize_for_json([{"text": h.payload["text"], "score": h.score, "skill": h.payload["skill_id"]} for h in hits[:top_k]])

            passages = [{"id": h.id, "text": h.payload["text"], "meta": {"skill": h.payload["skill_id"]}} for h in hits]
            rerank_request = RerankRequest(query=query, passages=passages)
            results = self.ranker.rerank(rerank_request)

            return sanitize_for_json([{"text": r["text"], "score": r["score"], "skill": r["meta"]["skill"]} for r in results[:top_k]])

        except Exception as e:
            print(f"Search error: {e}", file=sys.stderr)
            return []

    def get_available_skills(self) -> List[str]:
        if not self.enabled:
            return []

        try:
            res, _ = self.q_client.scroll(
                collection_name=self.collection_name,
                limit=1000,
                with_payload=True
            )
            return sorted(list(set(p.payload["skill_id"] for p in res if p.payload)))
        except Exception as e:
            print(f"Error getting available skills: {e}", file=sys.stderr)
            return []

    def delete_skill(self, skill_id: str) -> bool:
        if not self.enabled:
            return False

        try:
            self.q_client.delete(
                collection_name=self.collection_name,
                points_selector=Filter(must=[
                    FieldCondition(key="skill_id", match=MatchValue(value=skill_id))
                ])
            )
            print(f"Skill {skill_id} deleted from Qdrant", file=sys.stderr)
            return True
        except Exception as e:
            print(f"Error deleting skill: {e}", file=sys.stderr)
            return False
