import json
from langchain.text_splitter import CharacterTextSplitter

def chunk(input_txt, output_json, chunk_size=1000, overlap=100):
    with open(input_txt, 'r', encoding='utf-8') as f:
        text = f.read()
    splitter = CharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=overlap)
    chunks = splitter.split_text(text)
    data = [{"id": i, "text": c} for i,c in enumerate(chunks)]
    with open(output_json, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    chunk("data/circular_4001.txt", "data/chunks.json")
