from io import BytesIO
from PyPDF2 import PdfReader
from fastapi import UploadFile, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Document

ALLOWED_EXTENSIONS = {".pdf", ".txt"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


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

    # .pdf
    try:
        reader = PdfReader(BytesIO(raw_bytes))
        text_parts = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(text_parts).strip()
    except Exception:
        raise HTTPException(status_code=400, detail="Could not parse PDF file")
    text = text.replace("\x00", "")  # postgres не поддерживает null-байты в тексте
    if not text:
        raise HTTPException(status_code=400, detail="No extractable text found in PDF")
    return text


async def save_document(db: AsyncSession, user_id: int, filename: str, content: str) -> Document:
    document = Document(user_id=user_id, filename=filename, content=content)
    db.add(document)
    await db.commit()
    await db.refresh(document)
    return document