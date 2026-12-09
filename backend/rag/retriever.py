
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CHROMA_DIR = (
    PROJECT_ROOT
    / "data"
    / "knowledge_base"
    / "chroma_db"
)

COLLECTION_NAME = "postgresql_documentation"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


class PostgreSQLRetriever:

    def __init__(self):
        print("Loading embedding model...")
        self.model = SentenceTransformer(MODEL_NAME)

        print("Connecting to ChromaDB...")
        self.client = chromadb.PersistentClient(
            path=str(CHROMA_DIR)
        )

        self.collection = self.client.get_collection(
            name=COLLECTION_NAME
        )

        if self.collection.count() == 0:
            raise ValueError(
                "The PostgreSQL documentation collection is empty."
            )

        print(
            f"Retriever initialized with "
            f"{self.collection.count()} documentation chunks."
        )

    def retrieve(self, question, top_k=5):
        """
        Retrieve the most relevant documentation chunks
        for a natural-language question.
        """

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty.")

        if not isinstance(top_k, int) or isinstance(top_k, bool):
            raise ValueError("top_k must be an integer.")

        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        query_embedding = self.model.encode(
            [question],
            normalize_embeddings=True
        ).tolist()

        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=min(top_k, self.collection.count()),
            include=[
                "documents",
                "metadatas",
                "distances"
            ]
        )

        retrieved_chunks = []

        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]
        ids = results["ids"][0]

        for document, metadata, distance, chunk_id in zip(
            documents, metadatas, distances, ids
        ):
            retrieved_chunks.append({
                "id": chunk_id,
                "text": document,
                "title": metadata["title"],
                "source": metadata["source"],
                "chunk_index": metadata["chunk_index"],
                "distance": float(distance),
                "similarity": round(1 - float(distance), 4)
            })

        return retrieved_chunks


def retrieve_documentation(question, top_k=5):
    retriever = PostgreSQLRetriever()
    return retriever.retrieve(question, top_k)


if __name__ == "__main__":

    retriever = PostgreSQLRetriever()

    questions = [
        "Why does PostgreSQL choose a sequential scan instead of an index scan?",
        "How do outdated table statistics affect query execution plans?",
        "How can I investigate an expensive sort operation?",
        "What does VACUUM ANALYZE do?"
    ]

    for question in questions:

        print("\n" + "=" * 80)
        print(f"QUESTION: {question}")
        print("=" * 80)

        results = retriever.retrieve(question, top_k=3)

        for index, result in enumerate(results, start=1):

            print(f"\nResult {index}")
            print(f"Title: {result['title']}")
            print(f"Similarity: {result['similarity']}")
            print(f"Source: {result['source']}")
            print(f"Content:\n{result['text'][:700]}...")
