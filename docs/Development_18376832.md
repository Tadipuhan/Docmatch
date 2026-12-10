# v1.8.37.6.8.3.2 — Font Type3 & Glyph Recovery

Draft-only universal recovery candidate using exact hashes from existing GSL, Evergreen and MSC tables. Conflicting or unknown hashes remain replacement characters. Font-name ambiguity and ToUnicode mappings are not decoded by the new path. Existing preset decoders unchanged. All new Type3 results require manual review and cannot pass the read gate. Raw character codes may differ from PDF encoding; no automatic certification. Native span bounding boxes are retained, not guaranteed ink-tight. Regional OCR recommendation only; no OCR execution. No new dependencies.

Targeted tests: 10 passed, 12 skipped (0.60 s). New tests cover hash conflict, review gate and native coordinates, not actual Type3 PDF recovery. Windows GUI, full regression and actual Type3 samples remain untested.

