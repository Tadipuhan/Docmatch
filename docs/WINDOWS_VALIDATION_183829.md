# v1.8.38.2.9 — Windows & Real Document Validation (QA preparation)
No production engine changes. Windows execution and original shipping documents remain pending.

## Run locally
Back up Documents/DocMatch/templates/catalog.json. From the extracted source directory with existing dependencies installed, run:

```
scripts\qa\run_windows_validation.bat --tests --output qa_windows.json --pdf "C:\QA\sample.pdf"
```
Repeat --pdf for additional files. Use a new JSON output name each run. The runner reads PDF geometry/text counts, image counts and Type3 font flags; it does not validate extraction accuracy. A mixed candidate may simply contain a logo. It checks source hashes before and after inspection, not during subsequent GUI operations. Reports omit PDF paths and text, but test logs may contain local paths; review before sharing. Exit 0 means requested automated checks completed, not production approval.

## Manual UAT (record PASS / FAIL / NOT RUN for each document pair)
1. Record carrier, layout, native/scanned/Type3, page count and expected values independently from original PDFs.
2. Open Classic and Simple modes; verify selected template remains identical when switching.
3. Duplicate nearest template for a new layout; adjust regions, test extraction, compare against original.
4. Adjust annotation only on a separate draft; verify extraction settings unchanged. Validate and publish using applicable activation scope.
5. Open a different PDF with same layout and different values; verify actual values read, not stored references; record compatibility rejection if any.
6. Activate two nonconflicting layouts of one carrier; verify correct selection and ambiguous-match handling.
7. Compare PDF A/B; select subset of parameters; record selected fields and correction values.
8. Confirm a correction in Stage 2; return to Stage 1; verify selection, visibility, note identity and text.
9. Check Single/Grouped/Individual and independent offsets; inspect each page for overlap, crossings and covered values.
10. Export ON and OFF separately; compare each with corresponding preview, verify unchecked fields excluded and source PDFs unchanged.
11. Restart application; verify catalog persistence and active templates.
12. Record failure steps, expected/actual, screenshots, and sanitized report. Do not approve release if a required case fails or is untested.

## Coverage
Prioritize GSL, Evergreen, ANL/CNC/CMA CGM, Meratus, ONE, MSC, Maersk and custom carriers. Include native, scanned, Type3/hybrid, multi-page and new layouts. Use anonymized originals. Existing fixtures are not evidence of production accuracy.

## Local results
43 passed, 15 skipped, 0 failed; 4 bundled native PDF fixtures, 8 pages, unchanged hashes. Linux; PySide6 missing. Tesseract detected locally. No Windows UAT or original-document certification. See JSON for skip reasons. Stage 2 multi-region and full manual position migration remain unresolved.
