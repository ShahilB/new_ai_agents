from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import Settings
from .schemas import KnowledgeSource


TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


class LocalKnowledgeBase:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.embedding_client = OllamaEmbeddings(
            model=settings.embedding_model,
            base_url=settings.ollama_base_url,
        )
        self.chunker = RecursiveCharacterTextSplitter(
            chunk_size=settings.kb_chunk_size,
            chunk_overlap=settings.kb_chunk_overlap,
        )
        self.documents = self._load_documents(settings.knowledge_base_dir)
        self.chunks = self.chunker.split_documents(self.documents)
        self.chunk_embeddings: np.ndarray | None = None

    def retrieve(self, query: str, top_k: int) -> tuple[list[KnowledgeSource], str]:
        semantic_results = self._semantic_search(query, top_k)
        if semantic_results is not None:
            return semantic_results, "semantic"
        return self._lexical_search(query, top_k), "lexical"

    def _load_documents(self, knowledge_base_dir: Path) -> list[Document]:
        documents: list[Document] = []
        for path in sorted(knowledge_base_dir.glob("*.md")):
            content = path.read_text(encoding="utf-8")
            documents.append(
                Document(
                    page_content=content,
                    metadata={"source": path.name},
                )
            )
        return documents

    def _semantic_search(self, query: str, top_k: int) -> list[KnowledgeSource] | None:
        try:
            if self.chunk_embeddings is None:
                self.chunk_embeddings = np.array(
                    self.embedding_client.embed_documents(
                        [chunk.page_content for chunk in self.chunks]
                    ),
                    dtype=float,
                )

            query_embedding = np.array(
                self.embedding_client.embed_query(query),
                dtype=float,
            )
        except Exception:
            return None

        matrix = self.chunk_embeddings
        denominator = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_embedding)
        denominator = np.where(denominator == 0, 1e-12, denominator)
        scores = matrix @ query_embedding / denominator
        ranked_indices = np.argsort(scores)[::-1][:top_k]
        return [self._to_source(self.chunks[index], float(scores[index])) for index in ranked_indices]

    def _lexical_search(self, query: str, top_k: int) -> list[KnowledgeSource]:
        query_tokens = set(TOKEN_PATTERN.findall(query.lower()))
        scored_chunks: list[tuple[float, Document]] = []

        for chunk in self.chunks:
            text = chunk.page_content.lower()
            chunk_tokens = set(TOKEN_PATTERN.findall(text))
            overlap = len(query_tokens & chunk_tokens)
            source_bonus = (
                0.15 if any(token in chunk.metadata["source"].lower() for token in query_tokens) else 0.0
            )
            score = overlap + source_bonus
            scored_chunks.append((score, chunk))

        ranked = sorted(scored_chunks, key=lambda item: item[0], reverse=True)[:top_k]
        return [self._to_source(chunk, float(score)) for score, chunk in ranked]

    def _to_source(self, document: Document, score: float) -> KnowledgeSource:
        cleaned_excerpt = " ".join(document.page_content.split())
        return KnowledgeSource(
            source=document.metadata["source"],
            excerpt=cleaned_excerpt[:280],
            score=round(score, 4),
        )
