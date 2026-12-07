
import uuid
from pathlib import Path

import chromadb
from fastembed import TextEmbedding


VALID_DEPARTMENTS = {
    "general",
    "hr",
    "finance",
    "engineering"
}


class VectorStore:

    def __init__(self):
        Path("./chroma_db").mkdir(
            parents=True,
            exist_ok=True
        )

        self.client = chromadb.PersistentClient(
            path="./chroma_db"
        )

        self.embedding_model = TextEmbedding(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )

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
            n_results=top_k,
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

        return [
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
