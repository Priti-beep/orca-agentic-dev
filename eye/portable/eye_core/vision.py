from pathlib import Path
import mimetypes

ALLOWED={".png",".jpg",".jpeg",".webp",".gif",".bmp",".tif",".tiff"}

def inspect_image(path: str) -> dict:
    p=Path(path)
    if p.suffix.lower() not in ALLOWED: raise ValueError("Unsupported image type.")
    if not p.is_file(): raise FileNotFoundError("Image not found.")
    return {"filename":p.name,"mime_type":mimetypes.guess_type(p.name)[0] or "application/octet-stream",
      "bytes":p.stat().st_size,"capability":"Local image intake is ready. Optional OCR requires Tesseract. No person identification or face matching."}

def extract_text(path: str) -> dict:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return {"status":"optional_dependency_missing","text":"","message":"Install Pillow, pytesseract and the Tesseract OCR engine to enable local OCR."}
    return {"status":"ok","text":pytesseract.image_to_string(Image.open(path)),"message":"OCR extracts visible text only; it does not establish identity."}
