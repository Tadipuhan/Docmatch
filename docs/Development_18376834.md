# v1.8.37.6.8.3.4 — Adaptive Image Preprocessing

- Adaptive raster DPI: 400 for regions <=32 PDF points high, otherwise 300; bounded to 16 MP and minimum 100 DPI.
- PSM 7 for short wide regions (ratio >=4), otherwise PSM 6.
- Original grayscale first; optional percentile contrast stretch if confidence below 85 or empty. Retry accepted if nonempty and confidence improves by more than 5 points, or original empty. At most two OCR calls, 45 seconds each. Confidence is not accuracy.
- Pillow added to runtime and build requirements. No geometric transforms, no deskew, denoise or thresholding yet. Legacy OCR path unchanged. Results remain review-only.
- Tests: 22 passed in 0.97 s across tests/*183768*.py, including existing actual synthetic scan test; compileall passed. Windows GUI, real SWB, accuracy benchmark and full regression not tested.
