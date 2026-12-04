from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from ..config import get_settings
from ..db.models import Paper


settings = get_settings()


async def save_pdf(upload: UploadFile) -> dict[str, str | int]:
    if upload.content_type != "application/pdf":
        raise ValueError("Only PDF files are supported")

    original_filename = upload.filename or "document.pdf"
    storage_dir = Path(settings.upload_dir)
    storage_dir.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid4()}.pdf"
    stored_path = storage_dir / stored_filename

    content = await upload.read()

    if not content:
        raise ValueError("Uploaded PDF is empty")

    stored_path.write_bytes(content)

    return {
        "original_filename": original_filename,
        "stored_filename": stored_filename,
        "stored_path": str(stored_path),
        "size_bytes": len(content),
    }


def resolve_stored_pdf(paper: Paper) -> Path:
    storage_root = Path(get_settings().upload_dir).resolve()
    resolved_path = Path(paper.file_path).resolve()
    if not resolved_path.is_relative_to(storage_root):
        raise ValueError("Stored PDF path is outside the configured storage root")
    if not resolved_path.is_file():
        raise FileNotFoundError("Stored PDF is missing")
    return resolved_path
