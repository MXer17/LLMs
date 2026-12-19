
import chromadb
import ollama

from pathlib import Path
from app.config import settings

# Persistent local database
DB_DIR = Path(__file__).resolve().parents[2] / "data" / "chroma"
DB_DIR.mkdir(parents=True, exist_ok=True)

client = chromadb.PersistentClient(path=str(DB_DIR))

collection = client.get_or_create_collection(
    name="document_library",
    metadata={"hnsw:space": "cosine"}
)

ollama_client = ollama.Client(host=settings.ollama_base_url)


def create_embeddings(texts: list[str]) -> list[list[float]]:
    """Generate embeddings using the local Ollama model."""

    response = ollama_client.embed(
        model=settings.embedding_model,
        input=texts
    )

    return response["embeddings"]


def add_chunks(chunks: list[dict], document_id: str):
    """Generate embeddings and store document chunks."""

    if not chunks:
        return

    ids = [
        f"{document_id}_{chunk['metadata']['chunk_index']}"
        for chunk in chunks
    ]

    documents = [chunk["text"] for chunk in chunks]

    metadatas = [
        {
            **chunk["metadata"],
            "document_id": document_id
        }
        for chunk in chunks
    ]

    embeddings = create_embeddings(documents)

    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings
    )


def search_chunks(question: str, limit: int = 5):
    """Find the most relevant document chunks."""

    query_embedding = create_embeddings([question])[0]

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(limit, collection.count())
    )

    matches = []

    if not results["documents"] or not results["documents"][0]:
        return matches

    for i, document in enumerate(results["documents"][0]):
        matches.append({
            "text": document,
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i]
        })

    return matches
