import os, json, boto3

kendra = boto3.client("kendra", region_name="us-east-1")
INDEX_ID = os.getenv("KENDRA_INDEX_ID")

def main():
    with open("data/chunks.json", encoding="utf-8") as f:
        chunks = json.load(f)

    docs, batch = [], []
    for c in chunks:
        batch.append({
            "Id": str(c["id"]),
            "Title": f"Norma 4001 - trecho {c['id']}",
            "Blob": c["text"].encode("utf-8"),
            "ContentType": "PLAIN_TEXT"
        })
        if len(batch) == 10:
            kendra.batch_put_document(IndexId=INDEX_ID, Documents=batch)
            batch = []
    if batch:
        kendra.batch_put_document(IndexId=INDEX_ID, Documents=batch)

    print(f"Indexados {len(chunks)} chunks no Kendra {INDEX_ID}")

if __name__ == "__main__":
    main()
