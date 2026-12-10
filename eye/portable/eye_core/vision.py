from pathlib import Path
import hashlib
import mimetypes

ALLOWED={".png",".jpg",".jpeg",".webp",".gif",".bmp",".tif",".tiff"}

def inspect_image(path: str) -> dict:
    p=Path(path)
    if p.suffix.lower() not in ALLOWED: raise ValueError("Unsupported image type.")
    if not p.is_file(): raise FileNotFoundError("Image not found.")
    size=p.stat().st_size
    if size > 12 * 1024 * 1024: raise ValueError("Image exceeds the 12 MB local inspection limit.")
    result={"filename":p.name,"mime_type":mimetypes.guess_type(p.name)[0] or "application/octet-stream",
      "bytes":size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),
      "capability":"Local image intake. Provenance hints use file metadata and visible text only; no face recognition or identity matching."}
    try:
        from PIL import Image, ExifTags
        with Image.open(p) as image:
            result["width"],result["height"]=image.size
            raw=image.getexif()
            tags={ExifTags.TAGS.get(k,str(k)):v for k,v in raw.items()}
            # Deliberately exclude GPS, serial numbers, owner names and device identifiers.
            safe={}
            for key in ("DateTimeOriginal","DateTime","Software","Orientation"):
                value=tags.get(key)
                if value is not None: safe[key]=str(value)[:160]
            result["safe_metadata"]=safe
    except ImportError:
        result["metadata_note"]="Install Pillow to inspect dimensions and limited EXIF metadata."
    except Exception as exc:
        result["metadata_note"]="Image metadata could not be read: "+type(exc).__name__
    return result

def extract_text(path: str) -> dict:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return {"status":"optional_dependency_missing","text":"","message":"Install Pillow, pytesseract and the Tesseract OCR engine to enable local OCR."}
    text=pytesseract.image_to_string(Image.open(path))
    lines=[line.strip() for line in text.splitlines() if line.strip()]
    return {"status":"ok","text":text[:5000],"search_hints":lines[:12],
      "message":"OCR extracts visible text that may help search for a public source, watermark or publication. Text is not proof of image origin or a person's identity."}

def provenance_hints(path: str) -> dict:
    metadata=inspect_image(path)
    ocr=extract_text(path)
    return {"image":metadata,"ocr":ocr,
      "next_step":"Use distinctive OCR text, visible logos or watermarks as public-web search clues. A matching result is only a lead; verify the original publisher and date.",
      "not_supported":["Reverse face search","Identifying an unknown person from facial appearance","Private account discovery","GPS or device-serial extraction"]}
