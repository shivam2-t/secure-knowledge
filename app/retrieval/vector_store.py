
import logging
import os
import uuid
from pathlib import Path

import chromadb
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

from app.ingestion.text_splitter import split_text

logger = logging.getLogger(__name__)

RERANKER_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
CANDIDATE_MULTIPLIER = 4


VALID_DEPARTMENTS = {
    "employee",
    "hr",
    "finance"
}


class VectorStore:

    def __init__(self):
        db_path = os.getenv("VECTOR_DB_PATH", "./chroma_db")

        Path(db_path).mkdir(
            parents=True,
            exist_ok=True
        )

        self.client = chromadb.PersistentClient(
            path=db_path
        )

        self.embedding_model = TextEmbedding(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )

        self.reranker = None

        self.collection = self.client.get_or_create_collection(
            name="company_documents",
            metadata={"hnsw:space": "cosine"}
        )

    def add_documents(self, chunks, source, department):

        department = (department or "").strip().lower()

        if department not in VALID_DEPARTMENTS:
            raise ValueError("Invalid department")

        if not chunks:
            return 0

        embeddings = list(
            self.embedding_model.embed(chunks)
        )

        self.collection.add(
            ids=[str(uuid.uuid4()) for _ in chunks],
            documents=chunks,
            embeddings=[e.tolist() for e in embeddings],
            metadatas=[
                {
                    "source": source,
                    "department": department,
                    "chunk_index": i
                }
                for i in range(len(chunks))
            ]
        )

        return len(chunks)

    def add_sections(
        self,
        sections,
        source,
        department,
        version="unknown",
        date="unknown",
        doc_id=None,
        status=None
    ):
        """
        Index document sections with team, date, version and section
        metadata. Re-ingesting the same source overwrites its chunks.
        """
        department = (department or "").strip().lower()

        if department not in VALID_DEPARTMENTS:
            raise ValueError("Invalid department")

        ids, texts, metadatas = [], [], []

        for section_index, section in enumerate(sections):
            for chunk_index, chunk in enumerate(
                split_text(section["body"])
            ):
                ids.append(str(uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"{source}|{section_index}|{chunk_index}"
                )))
                texts.append(chunk)
                metadata = {
                    "source": source,
                    "department": department,
                    "section": section["title"],
                    "section_index": section_index,
                    "chunk_index": chunk_index,
                    "version": version,
                    "date": date
                }

                if doc_id:
                    metadata["doc_id"] = doc_id

                if status:
                    metadata["status"] = status

                metadatas.append(metadata)

        if not texts:
            return 0

        embeddings = list(self.embedding_model.embed(texts))

        self.collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=[e.tolist() for e in embeddings],
            metadatas=metadatas
        )

        return len(texts)

    def delete_source(self, source):
        """Remove every indexed chunk of one source file (ingest only)."""
        self.collection.delete(where={"source": source})

    def get_section(self, source, section, allowed_departments):
        """
        Return the text of one section, or None. A missing section and
        a section the caller may not see are indistinguishable.
        """
        if not allowed_departments:
            return None

        results = self.collection.get(
            where={
                "$and": [
                    {"source": source},
                    {"section": section},
                    {"department": {"$in": list(allowed_departments)}}
                ]
            }
        )

        documents = results.get("documents") or []
        metadatas = results.get("metadatas") or []

        if not documents:
            return None

        ordered = sorted(
            zip(documents, metadatas),
            key=lambda pair: pair[1].get("chunk_index", 0)
        )

        return {
            "content": "\n".join(doc for doc, _ in ordered),
            "metadata": ordered[0][1]
        }

    def list_sources(self, allowed_departments):
        """List visible documents only, with their metadata."""
        if not allowed_departments:
            return []

        results = self.collection.get(
            where={"department": {"$in": list(allowed_departments)}},
            include=["metadatas"]
        )

        sources = {}

        for metadata in results.get("metadatas") or []:
            entry = sources.setdefault(metadata["source"], {
                "source": metadata["source"],
                "department": metadata["department"],
                "version": metadata.get("version", "unknown"),
                "date": metadata.get("date", "unknown"),
                "sections": set()
            })

            if metadata.get("section"):
                entry["sections"].add(metadata["section"])

        return [
            {**entry, "sections": sorted(entry["sections"])}
            for entry in sorted(
                sources.values(), key=lambda e: e["source"]
            )
        ]

    def _rerank(self, query, candidates):
        """Re-score candidates with a cross-encoder; fall back to vector order."""
        try:
            if self.reranker is None:
                self.reranker = TextCrossEncoder(model_name=RERANKER_MODEL)

            scores = list(self.reranker.rerank(
                query, [c["content"] for c in candidates]
            ))
        except Exception:
            logger.warning("Reranker unavailable; using vector order")
            return candidates

        for candidate, score in zip(candidates, scores):
            candidate["score"] = float(score)

        return sorted(candidates, key=lambda c: c["score"], reverse=True)

    def search_documents(
        self,
        query,
        allowed_departments,
        top_k=5
    ):

        if not query or not query.strip():
            raise ValueError("Search query cannot be empty")

        if not isinstance(top_k, int) or isinstance(top_k, bool):
            raise ValueError("top_k must be an integer")

        if not 1 <= top_k <= 20:
            raise ValueError("top_k must be between 1 and 20")

        if not allowed_departments:
            return []

        if not set(allowed_departments).issubset(VALID_DEPARTMENTS):
            raise ValueError("Invalid department permissions")

        embedding = next(
            self.embedding_model.embed([query.strip()])
        ).tolist()

        results = self.collection.query(
            query_embeddings=[embedding],
            n_results=top_k * CANDIDATE_MULTIPLIER,
            where={
                "department": {
                    "$in": list(allowed_departments)
                }
            }
        )

        documents = results.get("documents") or [[]]
        metadatas = results.get("metadatas") or [[]]
        distances = results.get("distances") or [[]]

        if not documents or not documents[0]:
            return []

        candidates = [
            {
                "content": doc,
                "metadata": metadata,
                "distance": distance
            }
            for doc, metadata, distance in zip(
                documents[0],
                metadatas[0],
                distances[0]
            )
        ]

        return self._rerank(query.strip(), candidates)[:top_k]
