"""Gemini embeddings and an in-memory FAISS cosine index."""

import asyncio
import os

import faiss
import numpy as np
from google.genai import types

from domain import POLICIES


class PolicyIndex:
    def __init__(self, client):
        self.client = client
        self.model = os.getenv("CASE_EMBEDDING_MODEL", "gemini-embedding-001")
        self.index = None
        self.lock = asyncio.Lock()

    async def embed(self, texts, task_type):
        response = await self.client.aio.models.embed_content(
            model=self.model, contents=texts,
            config=types.EmbedContentConfig(task_type=task_type),
        )
        vectors = np.asarray([row.values for row in response.embeddings], dtype=np.float32)
        faiss.normalize_L2(vectors)
        return vectors

    async def search(self, query: str, limit: int = 2) -> list[dict]:
        async with self.lock:
            if self.index is None:
                vectors = await self.embed([text for _, _, text in POLICIES], "RETRIEVAL_DOCUMENT")
                index = faiss.IndexFlatIP(vectors.shape[1])
                index.add(vectors)
                self.index = index
        query_vector = await self.embed([query], "RETRIEVAL_QUERY")
        scores, ids = self.index.search(query_vector, limit)
        return [
            {"source_id": POLICIES[i][0], "category": POLICIES[i][1],
             "text": POLICIES[i][2], "score": round(float(score), 4)}
            for score, i in zip(scores[0], ids[0]) if i >= 0
        ]
