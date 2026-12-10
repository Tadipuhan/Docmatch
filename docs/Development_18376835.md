# v1.8.37.6.8.3.5 — OCR Coordinate Mapping
TSV word boxes and confidence are retained separately from the existing word count.
Mapping uses actual pixmap x/y origin and DPI, clips to the selected region, rejects invalid pixel boxes.
Visual Field Engine exposes ocr_words and coordinate_status in regional diagnostics only; read remains false for OCR candidates.
Rotated pages remain unsupported. No character-level boxes, production annotation or UI overlay.
Tests: 26 passed in 1.29s, including actual Tesseract on synthetic cropped PDF and 300/400 DPI mapping. Windows GUI and full regression not run.
No new dependencies. Existing preprocessing limitations remain.
