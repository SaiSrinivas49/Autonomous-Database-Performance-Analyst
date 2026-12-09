
import json
import hashlib
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CHUNKS_FILE = (
    PROJECT_ROOT
    / "data"
    / "knowledge_base"
    / "raw"
    / "document_chunks.json"
)

CHROMA_DIR = (
    PROJECT_ROOT
    / "data"
    / "knowledge_base"
    / "chroma_db"
)

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION_NAME = "postgresql_documentation"

BATCH_SIZE = 64


def load_chunks():
    if not CHUNKS_FILE.exists():
        raise FileNotFoundError(
            f"Chunks file not found: {CHUNKS_FILE}"
        )

    with open(CHUNKS_FILE, "r", encoding="utf-8") as file:
        chunks = json.load(file)

    if not chunks:
        raise ValueError("No documentation chunks found.")

    return chunks


def generate_chunk_id(chunk):
    """
    Generate a stable ID using the source URL and chunk index.
    This prevents collisions between different documents.
    """
    identifier = (
        f"{chunk['source']}_{chunk['chunk_index']}"
    )

    return hashlib.sha256(
        identifier.encode("utf-8")
    ).hexdigest()


def build_vector_store():
    chunks = load_chunks()

    print(f"Loaded {len(chunks)} documentation chunks.")

    print("Loading embedding model...")
    model = SentenceTransformer(MODEL_NAME)

    print("Initializing ChromaDB...")
    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )

    print("Generating embeddings and storing chunks...")

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]

        documents = [item["text"] for item in batch]

        embeddings = model.encode(
            documents,
            normalize_embeddings=True,
            show_progress_bar=False
        ).tolist()

        ids = [
            generate_chunk_id(item)
            for item in batch
        ]

        metadatas = [
            {
                "title": item["title"],
                "source": item["source"],
                "chunk_index": int(item["chunk_index"])
            }
            for item in batch
        ]

        collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas
        )

        processed = min(start + BATCH_SIZE, len(chunks))
        print(f"Processed {processed}/{len(chunks)} chunks")

    print("\nVector store creation completed!")
    print(f"Collection: {COLLECTION_NAME}")
    print(f"Stored documents: {collection.count()}")
    print(f"Database location: {CHROMA_DIR}")


if __name__ == "__main__":
    build_vector_store()
