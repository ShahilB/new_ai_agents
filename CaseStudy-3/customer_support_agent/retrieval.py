from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from langchain_core.base import BaseRetriever
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import KNOWLEDGE_BASE_DIR, settings
from .storage import keyword_score, load_json_records


def _truncate(text: str, limit: int = 260) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


class SupportKnowledgeBase:
    def __init__(self) -> None:
        self.articles = load_json_records(KNOWLEDGE_BASE_DIR / "articles.json")
        self.documents = self._build_documents()
        self.vector_store = self._build_vector_store()

    def _build_documents(self) -> list[Document]:
        splitter = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=120)
        documents: list[Document] = []
        for article in self.articles:
            source_text = "\n".join(
                [
                    article["title"],
                    article["summary"],
                    article["content"],
                    " ".join(article["tags"]),
                ]
            )
            for index, chunk in enumerate(splitter.split_text(source_text)):
                documents.append(
                    Document(
                        page_content=chunk,
                        metadata={
                            "article_id": article["id"],
                            "title": article["title"],
                            "product_area": article["product_area"],
                            "chunk_index": index,
                        },
                    )
                )
        return documents

    def _build_vector_store(self) -> InMemoryVectorStore | None:
        try:
            embeddings = GoogleGenerativeAIEmbeddings(
                model=settings.embedding_model,
            )
            vector_store = InMemoryVectorStore(embedding=embeddings)
            vector_store.add_documents(self.documents)
            return vector_store
        except Exception:
            return None

    def _lexical_search(self, query: str, limit: int) -> list[tuple[Document, float]]:
        ranked: list[tuple[Document, float]] = []
        for document in self.documents:
            score = keyword_score(
                query,
                f"{document.metadata['title']} {document.page_content}",
            )
            if score > 0:
                ranked.append((document, score))
        ranked.sort(key=lambda item: item[1], reverse=True)
        return ranked[:limit]

    def search(self, query: str, limit: int = 3) -> list[dict[str, Any]]:
        raw_results: list[tuple[Document, float]]
        if self.vector_store is not None:
            try:
                raw_results = self.vector_store.similarity_search_with_score(
                    query=query,
                    k=max(limit * 2, limit),
                )
            except Exception:
                raw_results = self._lexical_search(query, max(limit * 2, limit))
        else:
            raw_results = self._lexical_search(query, max(limit * 2, limit))

        deduped: list[dict[str, Any]] = []
        seen_article_ids: set[str] = set()
        for document, score in raw_results:
            article_id = document.metadata["article_id"]
            if article_id in seen_article_ids:
                continue
            seen_article_ids.add(article_id)
            deduped.append(
                {
                    "article_id": article_id,
                    "title": document.metadata["title"],
                    "product_area": document.metadata["product_area"],
                    "score": round(float(score), 4),
                    "excerpt": _truncate(document.page_content),
                }
            )
            if len(deduped) >= limit:
                break
        return deduped


@lru_cache(maxsize=1)
def get_knowledge_base() -> SupportKnowledgeBase:
    return SupportKnowledgeBase()
