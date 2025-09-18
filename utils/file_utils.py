import os
import docx
from PyPDF2 import PdfReader

def extract_text_from_file(file_path: str) -> str:
    """
    Extract text from a given file path.
    Supports .txt, .pdf, .docx. Returns empty string if fails.
    """
    text = ""
    ext = os.path.splitext(file_path)[1].lower()

    try:
        if ext == ".txt":
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()

        elif ext == ".pdf":
            with open(file_path, "rb") as f:
                reader = PdfReader(f)
                text = " ".join([page.extract_text() or "" for page in reader.pages])

        elif ext == ".docx":
            doc = docx.Document(file_path)
            text = "\n".join([para.text for para in doc.paragraphs])

        else:
            print(f"⚠️ Unsupported file type: {ext}")

    except Exception as e:
        print(f"⚠️ Failed to extract text from {file_path}: {e}")

    return text.strip()
