"""Uploads: validation, storage, text extraction from PDFs, images prepared for a model."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PyPdfError

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_SUFFIXES = IMAGE_SUFFIXES | {".pdf"}
MAX_FILES = 20
# Longest edge of images handed to a model. Phone photos are much larger than needed.
MODEL_IMAGE_EDGE = 2000

_UNCERTAIN = re.compile(r"\[\[unsicher:\s*(.*?)\s*\|\s*(.*?)\s*\]\]", re.DOTALL)


def save_uploads(uploads: list[UploadFile], target_dir: Path, max_bytes: int) -> list[Path]:
    """Store uploads as 01.jpg, 02.pdf, ... The client's file names are not used as paths."""
    if not uploads:
        raise HTTPException(status_code=422, detail="No file uploaded")
    if len(uploads) > MAX_FILES:
        raise HTTPException(status_code=422, detail=f"At most {MAX_FILES} files per upload")
    suffixes = [Path(upload.filename or "").suffix.lower() for upload in uploads]
    for suffix in suffixes:
        if suffix not in ALLOWED_SUFFIXES:
            raise HTTPException(status_code=415, detail="Only JPEG, PNG, WebP and PDF files are supported")
    target_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    try:
        for number, (upload, suffix) in enumerate(zip(uploads, suffixes, strict=True), start=1):
            path = target_dir / f"{number:02d}{suffix}"
            written = 0
            with path.open("wb") as handle:
                while chunk := upload.file.read(1024 * 1024):
                    written += len(chunk)
                    if written > max_bytes:
                        raise HTTPException(status_code=413, detail="File is too large")
                    handle.write(chunk)
            paths.append(path)
    except HTTPException:
        shutil.rmtree(target_dir, ignore_errors=True)
        raise
    return paths


def pdf_text(path: Path) -> tuple[str, int]:
    """Text layer of a PDF as Markdown with one heading per page, and the page count."""
    try:
        reader = PdfReader(path)
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except (PyPdfError, ValueError, OSError) as error:
        raise ValueError(f"Cannot read PDF: {error}") from error
    parts = [f"## Seite {number}\n\n{text}" for number, text in enumerate(pages, start=1) if text]
    return "\n\n".join(parts), len(pages)


def prepare_for_model(originals: list[Path], model_dir: Path) -> list[Path]:
    """Copy uploads into one folder in a form a model can read.

    Images are rotated according to EXIF, scaled down and stored as JPEG.
    PDFs are copied unchanged.
    """
    shutil.rmtree(model_dir, ignore_errors=True)
    model_dir.mkdir(parents=True)
    prepared: list[Path] = []
    for original in originals:
        if original.suffix.lower() == ".pdf":
            target = model_dir / original.name
            shutil.copyfile(original, target)
        else:
            target = model_dir / f"{original.stem}.jpg"
            try:
                with Image.open(original) as image:
                    image = ImageOps.exif_transpose(image).convert("RGB")
                    image.thumbnail((MODEL_IMAGE_EDGE, MODEL_IMAGE_EDGE))
                    image.save(target, "JPEG", quality=85)
            except (UnidentifiedImageError, OSError) as error:
                raise ValueError(f"Cannot read image {original.name}: {error}") from error
        prepared.append(target)
    return prepared


def uncertain_readings(text: str) -> list[dict]:
    """Passages the model marked as [[unsicher: read | alternative]]."""
    return [
        {"index": index, "read": match.group(1), "alternative": match.group(2)}
        for index, match in enumerate(_UNCERTAIN.finditer(text))
    ]


def resolve_uncertain_reading(text: str, index: int, value: str) -> str:
    matches = list(_UNCERTAIN.finditer(text))
    if not 0 <= index < len(matches):
        raise IndexError(index)
    match = matches[index]
    return text[: match.start()] + value + text[match.end() :]


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n\n[gekürzt]"
