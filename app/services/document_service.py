"""Extract and split uploaded incident knowledge documents."""
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import CHUNK_OVERLAP, CHUNK_SIZE, ALLOWED_EXTENSIONS


def extract_and_split(filename: str, file_bytes: bytes) -> list[Document]:
    """Convert PDF/TXT/MD bytes into metadata-bearing LangChain chunks."""
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file type. Upload a PDF, TXT or MD file.")

    source_name = Path(filename).name
    raw_documents: list[Document] = []

    if suffix == ".pdf":
        reader = PdfReader(BytesIO(file_bytes))
        for page_number, page in enumerate(reader.pages, start=1):
            page_text = (page.extract_text() or "").strip()
            if page_text:
                raw_documents.append(
                    Document(
                        page_content=page_text,
                        metadata={"source": source_name, "page": page_number},
                    )
                )
    else:
        text = file_bytes.decode("utf-8", errors="replace").strip()
        if text:
            raw_documents.append(
                Document(page_content=text, metadata={"source": source_name})
            )

    if not raw_documents:
        raise ValueError(
            "No readable text was found. Scanned PDFs need OCR, which is not part of this MVP."
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        add_start_index=True,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(raw_documents)

    for chunk_number, chunk in enumerate(chunks):
        chunk.metadata["chunk_id"] = chunk_number

    return chunks
