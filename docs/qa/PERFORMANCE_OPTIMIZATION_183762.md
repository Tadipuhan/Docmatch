# v1.8.37.6.2 — PDF Extraction & OCR Optimization

Native flexible extraction reuses page word lists and caches small PDF results by SHA-256 of the exact snapshot, ordered fields, aliases and word-level mode. Eight entries maximum; PDFs over 16 MiB bypass the cache; results over 20,000 words or 500,000 text characters bypass it. Copies isolate caller mutations. Cache is process-local.

PageOCR reuses successful nonempty results for identical PNG bytes, DPI, executable/model file metadata and environment digest when local eng.traineddata exists. Eight entries, up to 10,000 words each. Page indices are remapped. Existing OCR confidence, PSM and DPI rules remain unchanged. Restart after replacing runtime files; metadata does not fingerprint every DLL/config file. Region OCR and selective OCR policy unchanged.

Linux benchmark, 20 repetitions each, bundled ANL fixtures: before median 78.30 ms, after 41.09 ms. First run 101.85 vs 51.60 ms (single observations). No Windows or real OCR benchmark. Focused tests: 8 passed including mocked OCR. No full regression run.
