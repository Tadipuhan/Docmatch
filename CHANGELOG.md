## v1.8.37.6.4.1 — Meratus extraction correction (partial)

- Correct native SWB Final Destination, Invoice Number, Net Weight and continuation bounds.
- Exclude non-cargo continuation pages; OCR draft without existing annotation overlays.
- Preserve original draft net weight as review-required.
- Focused QA: 10 passed, 2 skipped, 1 existing baseline failure (flexible reference). Windows GUI and full annotation layout not verified.

## v1.8.37.6.4 — PDF Preview & Annotation Optimization

- Byte-bounded raster LRU for inspection and correction previews; exact zoom keys and document lifecycle invalidation.
- Existing annotation layout and export unchanged. GUI validation pending.

## v1.8.37.6.3.1 - Background Processing Regression Fix

- Update PL/SI architecture contract and test composite record forwarding through worker IPC.
- Synchronize application and package version. No comparison algorithm changes.

# v1.8.37.6.3

- Isolated Waybill comparison worker, modal progress and discard-on-cancel.
- Added subprocess parity and failure tests. Windows GUI validation pending.

## v1.8.37.6.2.1 - Windows QA Encoding Fix

- Explicit UTF-8 reads in 16 test modules; UTF-8 mode in both QA launchers.
- Include PDF/OCR cache tests in default QA. No engine changes.

## v1.8.37.6.2 — PDF Extraction & OCR Optimization

- Bounded session caches for flexible PDF extraction and PageOCR; reuse page word lists. See docs/qa/PERFORMANCE_OPTIMIZATION_183762.md.

## v1.8.37.6.1 — Performance Profiling & Baseline

- Opt-in aggregate timing and optional process memory reporting.
- Fixture benchmark and Windows diagnostic launchers.
- No extraction, annotation or comparison algorithm changes.

# Changelog

## v1.8.37.5.4 — Project Structure Refactoring & Cleanup
- Relokasi 57 modul aplikasi ke package `src/docmatch_app`, import absolut package.
- Entry point root dan worker headless; path resource source/frozen dipusatkan.
- Pemisahan Tesseract ke `runtime/tesseract`, runtime Python dan tools dipertahankan.
- Konsolidasi 55 duplikasi identik; arsip salinan berbeda dan legacy.
- Build/QA/preflight dipindah dan path disesuaikan.
- Data pengguna dipisahkan dari source; lokasi katalog aktif tidak diubah.
- Dokumentasi developer, mapping, audit dan tes struktur ditambahkan.
- Tiga file tes dengan collection error sebelum refactoring diarsipkan; enam kegagalan lama dalam suite aktif belum diperbaiki.
- Tidak mengubah algoritma atau UI, kecuali label versi. Performance Optimization belum dimulai.
