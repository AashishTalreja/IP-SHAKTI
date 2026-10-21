import chromadb, random, tempfile

c = chromadb.PersistentClient(path=tempfile.mkdtemp())
col = c.get_or_create_collection("test_col", metadata={"hnsw:space": "cosine"})
for i in range(3):
    col.upsert(
        ids=[f"{i}-{j}" for j in range(16)],
        embeddings=[[random.random() for _ in range(1024)] for _ in range(16)],
        documents=["x"] * 16,
    )
print("ok", col.count())