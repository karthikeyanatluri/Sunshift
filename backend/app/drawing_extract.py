"""Local text extraction and optional Tesseract OCR. No geometry inference."""
import json
import sys
import shutil
import subprocess
import os
from pathlib import Path

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 30
MAX_LABELS = 300

def ocr_engine():
    found=shutil.which("tesseract")
    if found:return found
    candidate=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"Tesseract-OCR"/"tesseract.exe"
    return str(candidate) if candidate.is_file() else None

def ocr(data,engine):
    result=subprocess.run([engine,"stdin","stdout","--psm","11"],input=data,capture_output=True,timeout=7,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if result.returncode:raise ValueError("Local OCR could not read this image.")
    return result.stdout.decode("utf-8",errors="replace")

def extract_image(data):
    if len(data)>MAX_BYTES or not (data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff") or (data.startswith(b"RIFF") and data[8:12]==b"WEBP")):raise ValueError("Choose a valid PNG, JPEG or WebP up to 10 MB.")
    engine=ocr_engine()
    if not engine:return {"labels":[],"ocr_available":False,"ocr_used":False,"ocr_note":"Local Tesseract OCR is not installed. Enter room labels manually."}
    lines=[s.strip() for s in ocr(data,engine).splitlines() if s.strip() and len(s.strip())<=200]
    return {"labels":[{"text":s} for s in lines[:MAX_LABELS]],"truncated":len(lines)>MAX_LABELS,"ocr_available":True,"ocr_used":True}


def extract(pdf):
    try:
        import fitz
    except ImportError:
        raise ValueError("PDF extraction requires PyMuPDF in an available local Python environment.")
    if len(pdf) > MAX_BYTES or not pdf.startswith(b"%PDF-"):
        raise ValueError("Choose a valid PDF of up to 10 MB.")
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        if doc.needs_pass:
            raise ValueError("Password-protected PDFs are not supported.")
        labels = [];engine=ocr_engine();ocr_used=False;scanned=0;ocr_note=""
        truncated = len(doc) > MAX_PAGES
        for i in range(min(len(doc), MAX_PAGES)):
            page=doc[i];raw_text=page.get_text("text")
            if not raw_text.strip():
                scanned+=1
                if engine and scanned<=2:
                    scale=min(2.0,(8_000_000/max(1,page.rect.width*page.rect.height))**0.5)
                    try:raw_text=ocr(page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False).tobytes("png"),engine);ocr_used=True
                    except (ValueError,subprocess.TimeoutExpired):ocr_note="OCR could not read every scanned page; review manually."
                elif not engine:ocr_note="Local Tesseract OCR is not installed; scanned pages need manual review."
                else:ocr_note="OCR is limited to two scanned pages per upload."
            for raw in raw_text.splitlines():
                text = raw.strip()
                if not text:
                    continue
                if len(text) > 200:
                    truncated = True
                    continue
                if len(labels) >= MAX_LABELS:
                    truncated = True
                    break
                labels.append({"page": i+1, "text": text})
            if len(labels) >= MAX_LABELS:
                break
        return {"labels":labels,"truncated":truncated,"pages":min(len(doc),MAX_PAGES),"ocr_available":bool(engine),"ocr_used":ocr_used,"ocr_note":ocr_note}


if __name__ == "__main__":
    try:
        print(json.dumps((extract_image if "--image" in sys.argv else extract)(sys.stdin.buffer.read(MAX_BYTES+1)),ensure_ascii=True))
    except Exception as exc:
        print(json.dumps({"error":str(exc)},ensure_ascii=True))
        sys.exit(1)
