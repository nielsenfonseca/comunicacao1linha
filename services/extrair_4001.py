import PyPDF2

def extract(pdf_path, txt_path):
    with open(pdf_path, 'rb') as f:
        reader = PyPDF2.PdfReader(f)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
    with open(txt_path, 'w', encoding='utf-8') as out:
        out.write(text)

if __name__ == "__main__":
    extract("data/CartaCirc_4001.pdf", "data/circular_4001.txt")
