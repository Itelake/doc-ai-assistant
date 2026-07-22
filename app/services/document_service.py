from io import BytesIO
from PyPDF2 import PdfReader
from fastapi import UploadFile, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Document
import tiktoken
from app.services.embedding_service import embed_texts


ALLOWED_EXTENSIONS = {".pdf", ".txt"}
MAX_FILE_SIZE = 10 * 1024 * 1024  
_encoding = tiktoken.get_encoding("cl100k_base")

async def extract_text(file: UploadFile) -> str:
    filename = file.filename or ""
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{extension}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    raw_bytes = await file.read()

    if len(raw_bytes) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File too large (max 10 MB)")

    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    if extension == ".txt":
        try:
            return raw_bytes.decode("utf-8").replace("\x00", "")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="Could not decode .txt file as UTF-8")

    try:
        reader = PdfReader(BytesIO(raw_bytes))
        text_parts = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(text_parts).strip()
    except Exception:
        raise HTTPException(status_code=400, detail="Could not parse PDF file")
    text = text.replace("\x00", "")  
    if not text:
        raise HTTPException(status_code=400, detail="No extractable text found in PDF")
    return text


async def save_document(db: AsyncSession, user_id: int, filename: str, content: str) -> Document:
    document = Document(user_id=user_id, filename=filename, content=content)
    db.add(document)
    await db.commit()
    await db.refresh(document)
    return document


def count_tokens(text: str) -> int:
    return len(_encoding.encode(text))


def split_into_chunks(text: str, chunk_size: int = 500, overlap: int = 75) -> list[str]:
    separators = ["\n\n", "\n", ". ", " ", ""]

    def _split(text: str, seps: list[str]) -> list[str]:
        if count_tokens(text) <= chunk_size:
            return [text] if text.strip() else []

        separator = seps[0]
        remaining = seps[1:] if len(seps) > 1 else [""]

        if separator == "":
            return _split_by_tokens(text)

        parts = text.split(separator)
        chunks: list[str] = []
        current = ""

        for part in parts:
            candidate = current + separator + part if current else part
            if count_tokens(candidate) <= chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                if count_tokens(part) > chunk_size:
                    chunks.extend(_split(part, remaining))
                    current = ""
                else:
                    current = part

        if current:
            chunks.append(current)

        return chunks

    def _split_by_tokens(text: str) -> list[str]:
        tokens = _encoding.encode(text)
        step = max(chunk_size - overlap, 1)
        return [
            _encoding.decode(tokens[i:i + chunk_size])
            for i in range(0, len(tokens), step)
        ]

    raw_chunks = _split(text, separators)
    return [c.strip() for c in raw_chunks if c.strip()]


async def save_chunks(db: AsyncSession, document_id: int, chunks: list[str]) -> None:
    from app.models import DocumentChunk

    embeddings = embed_texts(chunks, input_type="document")

    db.add_all([
        DocumentChunk(document_id=document_id, content=chunk, embedding=embedding)
        for chunk, embedding in zip(chunks, embeddings)
    ])
    await db.commit()