# EYE Portable v0.2.0

Copy this folder to a USB drive. Requires Python 3.10+ on the host computer and internet for public search. No Docker or paid search API is required. Start with START_EYE_WINDOWS.bat or START_EYE_MAC_LINUX.sh; the local dashboard binds only to 127.0.0.1:8765. SQLite history is stored in ./data on the USB drive.

Modules: public business research, entity targeting, source-match verification, URL deduplication/correlation foundation, local SQLite memory, local image intake and optional OCR. OCR requires Pillow, pytesseract and the Tesseract engine.

Discord remains the existing Cloudflare Worker adapter in ../worker.js. It runs independently of the USB copy. This local server is not exposed to Discord or the public internet.

Privacy: business/public-interest research only. No face recognition, private-person identification/tracking, personal contact discovery or vehicle-owner lookup. Queries are sent to public search providers; do not submit confidential data.

Limitations: results are not exhaustive; snippets are not proof. Verify original sources and publication dates.
