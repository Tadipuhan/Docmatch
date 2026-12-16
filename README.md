# v1.8.38.1.7 — Preview & Export Production Synchronization
Development build, partial synchronization. Existing render snapshot now also feeds margin preview and export; margin editor uses the same groups. Inline worker results are checked against current snapshot fingerprint and source digest. Source destination aliases are rejected in notes writers and main Waybill export. Manual-only inline operations accepted. No new dependencies. Targeted Linux pytest: 190 passed, 5 skipped, 607 deselected, 7.59s. GUI Windows, real SWB, full regression and Stage 2 synchronization remain pending. ON/OFF remain distinct layouts; no shared resolved geometry cache for export. Export regenerates current state; preview overlays may differ until refreshed. Historical nine baseline failures unresolved.
# v1.8.38.1.6 — Parent–Child Region Integration
Development build. After validated template confirmation, a tri-state region dialog selects areas within multi-region fields. Selection is cached in memory for the same template ID and field geometry. Region IDs are ordinal within that template revision. Partial text comparisons require unique aligned tokens and unchanged anchors; ambiguous or non-text partial selections go to review without annotations. Whole-field behavior remains unchanged. Position keys use the full examined record. Preview/export and Windows GUI are not certified; Stage 2 and saved-session selection persistence are not implemented. No new dependencies. Linux targeted QA: 183 passed, 5 skipped, 607 deselected, 11.54s. Full regression pending.

# v1.8.38.1.5 — Independent Position Integration
Production split findings carry the editor position key and full region anchor through inspection groups to the existing layout planner. Grouped identity uses all page regions, including unchanged ones. Ambiguous spatial blocks fall back to automatic placement without inheriting a field offset. Existing draft storage and reset are reused. Manual offsets are relative PDF points and clamped when the box fits. Existing session overrides still take precedence. No new GUI controls, dependencies or production drag persistence. Windows UAT and full regression pending.

# v1.8.38.1.4 — Production Multi-Annotation Integration
Persist per-field annotation_mode in existing layout configuration; old templates default to single. Grouped splits verified text substitutions by page; individual splits by region. Only unique, position-aligned token substitutions with unchanged anchors are supported; ambiguous, numeric, insertion/deletion and reordered values retain legacy whole-field correction. Separate finding IDs and mark metadata preserve region grouping. No parent-child numbering, independent position integration or full export certification yet. Windows UAT pending.

# v1.8.38.1.3 — Comparison Settings Integration
Existing template rules were already called for override fields. This release centralizes production record validation, records rule/outcome diagnostics, and expands regression coverage. Existing carrier presets remain unchanged. Nonzero tolerance remains review-only; OCR candidates cannot match. Aliases remain limited to the existing flexible reference path. No new GUI controls or dependencies. Windows UAT and full regression pending.

# v1.8.38.1.2 — Production Hybrid Extraction Integration
Template override enables regional OCR and bounded per-document cache. Native and supported Type3 candidates require readable regions and advisory candidate validation. OCR and uncertain glyphs remain review-only; invalid records expose no production word geometry. Region instances retained internally; not yet selectable in inspection. Existing carrier preset extraction still runs for built-in carriers before override. Reuse dialog labels review values; confirmation does not promote OCR. No new dependencies.
QA: 118 passed, 4 skipped, 641 deselected, 5.17s (Linux direct pytest). Four new tests use synthetic PDFs and mock template eligibility; two mock OCR responses, one actual Tesseract. Full regression and Windows GUI not run. Baseline nine failures unresolved.

# v1.8.38.1.1 — Template Publish & Activation System

Baseline: v1.8.38.0 Release Candidate. Local catalog gains optional active_templates mapping (profile -> draft ID and validation proof digest). One active draft per shipping line. Publish requires existing validation, supported fields and mapped regions. Compatible active draft takes priority; otherwise existing manual validated selection remains. No automatic bypass of PDF checks or confirmation. Deactivation does not delete the draft. Editing, changing validation evidence, deletion and restoration invalidate activation; restored backups require revalidation. Explicit publish/deactivate recorded in history. Catalog writes remain atomic, without cross-process locking. Older application versions do not understand the new catalog key; backup before updating.

## Windows inspection
1. Backup application and local catalog (Documents/DocMatch/templates/catalog.json).
2. Update source while preserving working .venv.
3. Open Template Manager, select validated draft, expand template actions, click Publish & Aktifkan and confirm.
4. Restart application; verify AKTIF PRODUKSI.
5. Menu Pemeriksaan: select matching shipping line, input validated PDF B, check Gunakan Template Manager and compare. Confirm offered template.
6. Deactivate, switch to another validated draft, edit active draft, verify status invalidation and revalidation requirement.
7. Run scripts\qa\run_release_validation.bat and scripts\qa\run_full_regression.bat.

QA: 114 passed, 4 skipped, 641 deselected in 6.12 s (Linux targeted pytest); 27 passed, 2 skipped in overlapping lifecycle subset. Full regression and Windows GUI not run. Previous baseline 9 failures remain unresolved. No changes to OCR or annotation engine. Next: v1.8.38.1.2 Production Hybrid Extraction Integration.

---
# v1.8.38.0 — Stable Release candidate (HOLD)
Baseline v1.8.37.6.8.8.1. Version metadata updated; production algorithms unchanged.
New scripts\qa\run_release_gate.bat checks full regression XML for minimum baseline count (757), errors and skips. This is a conservative evidence check, not certification of report provenance or test coverage.
Inherited root full regression XML archived to avoid confusing it with a new Windows report.
Targeted baseline: 112 passed, 4 skipped, 641 deselected, 6.01 s, before version metadata change.
Inherited full regression: 568 passed, 9 failed, 178 skipped (v6.8.8).
Production multi-region selection and independent positioning remain incomplete; Windows UAT and carrier OCR/Type3 validation pending. No stable certification. No new dependencies.

Final full regression (Linux): 570 passed, 9 failed, 178 skipped, 757 total, 114.92 s. Failures: test_both_styles_follow_switch_and_verified_fields, test_on_editor_reuses_off_override_and_preserves_all_characters, test_gui_wiring_and_persistent_mode_source, test_meratus_bl_dense_cards, test_letter_that_mentions_meratus_is_still_a_flexible_reference, test_one_shipper_prefers_upper_reference_space, test_correction_lane_is_strictly_top_to_bottom_independent_of_input_order, test_agent_is_not_cargo_but_is_retained_separately, test_worker_serializes_comparison_pairs.

---
# v1.8.37.6.8.8.1 — Windows Regression Environment & Legacy API Fix
Baseline: official v6.8.8 ZIP. Both legacy test files reported on Windows are absent from active tests in baseline and already archived. Overlay extraction can leave stale copies. No production annotation API restored or changed.
New runner prints interpreter, checks imports, reports OCR readiness, forwards arguments and stops on known stale files. Explicit --quarantine-legacy moves only the two known filenames to timestamped archive/local_legacy_backup; use clean extraction for other stale files. Existing .bak files are untouched.
QA dependencies pypdf and pdfplumber added to requirements-dev.txt, not production requirements. OCR coordinate test uses application runtime discovery and synthetic PDF raster instead of external font.
Windows: extract into a new directory; retain existing working .venv in its original location if using overlay. For existing folder after overlay run scripts\qa\run_regression_preflight.bat --quarantine-legacy, then scripts\qa\run_release_validation.bat and scripts\qa\run_full_regression.bat. If missing dependencies, use the interpreter printed by preflight to install requirements-dev.txt. No automatic install. OCR missing warns; skipped tests are not certification.
Local direct pytest: 112 passed, 4 skipped, 641 deselected, 4.83 s. Preflight correctly blocked local missing PySide6 and xlrd. Windows batch execution and full regression not performed. User Windows diagnostic baseline: 111 passed, 3 skipped, 641 deselected with two stale files excluded. Full production integration remains incomplete.

---
# v1.8.37.6.8.8 — Regression Testing & Template Validation
Baseline: v1.8.37.6.8.7.
Single-sample evidence now checks template ID, fingerprint, complete rows, expected strings, zero errors/reviews and preview. Hardlink alias output is rejected before rendering.
Targeted regression: 110 passed, 4 skipped, 641 deselected, 5.39 s.
Run scripts\qa\run_release_validation.bat and scripts\qa\run_full_regression.bat on Windows.
Production multi-region selection and independent positioning remain unintegrated; no stable release certification. No new dependencies. Reports are local session evidence, not cryptographic attestations.

---
# v1.8.37.6.8.7 — Preview & Export Synchronization

Shared render snapshot for inline preview worker and inline PDF export.
Preserves complete group geometry, selected findings, manual notes, normalized match checks, manual layouts and protected regions. No new dependencies.
QA: 47 passed, 701 deselected, 2.69 s (targeted). Synthetic worker/direct raster parity and source byte preservation.
Limitations: production grouping remains per page/field; template instance offsets and per-region selection are not integrated. OFF remains existing writer. Full regression and Windows GUI not run. Six inherited technical debt items remain; source-contract tests outside targeted suite not revalidated. Snapshot captured separately at each render/export; not a frozen preview export.

# v1.8.37.6.8.6 — Parent–Child Inspection Panel (partial integration)
Stage 1 Waybill: stable hierarchical display labels for existing findings, parent expansion retained on repopulation, navigation to first mark and read-only location children for multiple examined marks. Existing parent/finding checkboxes and integer export IDs remain unchanged. Location children are not independent correction selections; draft multi-annotation instances and offsets are not yet connected to production findings. Preview/export synchronization remains pending. Targeted regression: 46 passed, 701 deselected, 2.55 s before final navigation guard adjustment. Windows GUI and full regression not run. Six inherited technical debt items remain.

# v1.8.37.6.8.5 — Independent Annotation Positioning

Per-instance draft offsets, outline drag, selected-instance reset. Targeted regression: 44 passed, 701 deselected, 3.29 s. Windows GUI not tested; production synchronization and cargo clustering unchanged. Automatic boxes may reflow around manually positioned boxes.

## v1.8.37.6.8.4.1 — Multi-Annotation Region Separation Fix

Draft Cargo Description: spatial separation of distant verified word blocks within a mapped region. Single unchanged; Grouped lists blocks; Individual has distinct block keys. Stale preview cleared on setting changes. Synthetic QA: 43 passed, 701 deselected. Actual GSL PDF and Windows GUI not verified. Spatial grouping is heuristic; use explicit regions for precise control. Production comparison/export unchanged.

## v1.8.37.6.8.4 — Multi-Annotation Engine

Draft preview: Single / Grouped / Individual; verified region identity. See docs/Development_1837684.md for scope and limitations.

# v1.8.37.6.8.3.9.1 — Hybrid Extraction Regression Reconciliation
Three obsolete source-level contracts reconciled: allow selective horizontal strike but not connectors; preserve leader_style in editable manifest; verify delegated show_original export and no source save. Production algorithms unchanged. 14 focused tests passed (2.24s); 36 hybrid tests passed (2.39s). Full run timed out, no final count. Six baseline findings remain open: match box width, dense Meratus cards, Meratus reference Vessel, ONE Shipper positioning, right lane ordering, auxiliary agent. Windows UAT pending. Development can continue; stable release not certified.


## v1.8.37.6.8.3.9 — Hybrid Extraction Regression Testing
36 targeted passed; baseline full suite 549 passed / 9 failed / 178 skipped. Release gate HOLD. See docs/Development_18376839.md.

# v1.8.37.6.8.3.8 — Extraction Caching & Performance

Session-local bounded extraction cache and editor timing. See docs/Development_18376838.md.

# v1.8.37.6.8.3.7 — Confidence & Extraction Validation
Draft advisory validation: region status candidate/review/unavailable; OCR mean >=85 and each mapped word >=70, geometry and suspect characters; exact Container Number label format check (not checksum). OCR always review. production_allowed=False is diagnostic only; legacy read and production callers unchanged. No new dependencies. Targeted tests: 32 passed in 1.37s. Windows GUI, full regression and production calibration not tested.

## v1.8.37.6.8.3.6 — Multi-Region & Multi-Page Extraction
Ordered draft aggregation, per-region diagnostics and partial status. See docs/Development_18376836.md.

# v1.8.37.6.8.3.5 — OCR Coordinate Mapping
TSV word boxes and confidence are retained separately from the existing word count.
Mapping uses actual pixmap x/y origin and DPI, clips to the selected region, rejects invalid pixel boxes.
Visual Field Engine exposes ocr_words and coordinate_status in regional diagnostics only; read remains false for OCR candidates.
Rotated pages remain unsupported. No character-level boxes, production annotation or UI overlay.
Tests: 26 passed in 1.29s, including actual Tesseract on synthetic cropped PDF and 300/400 DPI mapping. Windows GUI and full regression not run.
No new dependencies. Existing preprocessing limitations remain.

# v1.8.37.6.8.3.4 — Adaptive Image Preprocessing

- Adaptive raster DPI: 400 for regions <=32 PDF points high, otherwise 300; bounded to 16 MP and minimum 100 DPI.
- PSM 7 for short wide regions (ratio >=4), otherwise PSM 6.
- Original grayscale first; optional percentile contrast stretch if confidence below 85 or empty. Retry accepted if nonempty and confidence improves by more than 5 points, or original empty. At most two OCR calls, 45 seconds each. Confidence is not accuracy.
- Pillow added to runtime and build requirements. No geometric transforms, no deskew, denoise or thresholding yet. Legacy OCR path unchanged. Results remain review-only.
- Tests: 22 passed in 0.97 s across tests/*183768*.py, including existing actual synthetic scan test; compileall passed. Windows GUI, real SWB, accuracy benchmark and full regression not tested.

---

# v1.8.37.6.8.3.3 — Universal Regional OCR

OCR region opsional pada Visual Field Editor; kandidat memerlukan verifikasi. Lihat docs/Development_18376833.md.

# v1.8.37.6.8.3.2 — Font Type3 & Glyph Recovery

Draft-only universal recovery candidate using exact hashes from existing GSL, Evergreen and MSC tables. Conflicting or unknown hashes remain replacement characters. Font-name ambiguity and ToUnicode mappings are not decoded by the new path. Existing preset decoders unchanged. All new Type3 results require manual review and cannot pass the read gate. Raw character codes may differ from PDF encoding; no automatic certification. Native span bounding boxes are retained, not guaranteed ink-tight. Regional OCR recommendation only; no OCR execution. No new dependencies.

Targeted tests: 10 passed, 12 skipped (0.60 s). New tests cover hash conflict, review gate and native coordinates, not actual Type3 PDF recovery. Windows GUI, full regression and actual Type3 samples remain untested.

# v1.8.37.6.8.3.1 — Document & Region Detection

Implementasi: diagnostik read-only per region dan API klasifikasi dokumen; bukti native words, glyph mencurigakan, Type3 tingkat halaman dan overlap gambar. Visual Field Editor menampilkan jenis dan rekomendasi; preview region mengembalikan region_detection. Status ekstraksi dan parser lama tidak diubah. Cache bukti per halaman menggunakan cache sesi yang sudah ada.

Pengujian terarah: 15 passed, 4 skipped, 1.00 s. Pengujian Type3 menggunakan bukti sintetis, bukan PDF Type3 aktual. GUI Windows dan full regression belum diuji. OCR dan recovery baru belum dijalankan. Ambang overlap gambar 5% merupakan heuristik, bukan confidence; logo, hidden text, vector outlines dan glyph salah yang tampak normal dapat menyebabkan klasifikasi tidak tepat. Tidak ada library baru.

## v1.8.37.6.8.2 — Annotation Simulation Mode

Seven preview modes; shared selective strike renderer; simulation only.

# DocMatch v1.8.37.6.8.1 — Universal Template Integration

## Dokumentasi Rutin 002 — Implementation Report
Annotation Layout Editor kini membaca region Visual Field Editor secara otomatis untuk profil custom. Untuk profil bawaan, pengguna dapat memilih mode region melalui checkbox; mode preset tetap default. Region kosong, halaman hilang, glyph tidak dikenal dan region tidak terbaca tidak menghasilkan anotasi yang diklaim valid. Tidak ada perubahan pada gate validasi produksi atau algoritma drag & drop.

Cara penggunaan: buat draft custom, petakan region pada Visual Field Editor, simpan draft, buka Annotation Layout Editor, buka PDF contoh, pilih parameter atau semua parameter, lalu render preview. Periksa status region sebelum menyimpan layout dan lanjutkan Template Validation.

Batasan: native text dan pemulihan Type3 yang sudah didukung; OCR generik baru tidak ditambahkan. Template custom produksi tetap membutuhkan validasi sampel. Multi-annotation dan simulasi coretan belum termasuk.


---
# v1.8.37.6.7.4 — Manual Position Override

Manual offsets override collision avoidance in the draft planner. Overlaps are reported; page margins remain enforced. Targeted tests: 6 passed. Windows GUI not verified.

# v1.8.37.6.7.3 — Interactive Annotation & Validation Feedback

Drag a rendered correction box; a ghost and provisional line follow the pointer. Release to regenerate the PDF using a per-field anchor-relative offset. Unsafe positions are rejected. Reset position restores automatic layout. Existing draft settings remain compatible. Validation uses a separate Python process, indeterminate progress and elapsed time, cancellation and JSON result/error. No measured per-field progress yet. Windows GUI and portable runtime require verification. Targeted tests: 17 passed, 1 skipped (Qt). Prior full regression reports remain historical.

# v1.8.37.6.7.2 — Template Manager Hotfix

- Explicit annotation side takes precedence among safe candidates; fallback remains permitted and is reported in simulation.
- Higher-density preview raster with logical display size preserved.
- Validation dialog displays running status and avoids GUI PDF drawing while worker is active; redraw after completion. Worker remains QThread, not process isolated.
- Independent expected values remain required for passing validation.
- Focused tests: 26 passed, 3 skipped (optional real sample / Qt). Windows and full regression not run. Actual GSL sample from recording unavailable.
- Prior release gates remain unresolved.

# v1.8.37.6.7.1 — Regression Suite Reconciliation

Full discovery restored; 694 executed cases: 507 passed, 9 failed, 178 skipped. All nine failures reproduced on v1.8.37.6.7. One additional threshold test passed separately. Two historical test files archived; coverage equivalence pending. Stable release blocked pending triage and Windows validation. See docs/qa/RECONCILIATION_1837671.md.

## v1.8.37.6.7 — Performance Benchmark & Regression Testing\n\nAdded two-fixture baseline benchmark, full-discovery QA runner, report consolidation and regression tests. No intended engine behavior changes. See docs/qa/REGRESSION_183767.md.\n\n# v1.8.37.6.6 — Final Performance & Stability (RC)

Atomic comparison worker result publication; repeated ANL fixture benchmark and release validation checklist. Run `scripts\qa\run_final_stability.bat --repeats 20` and `scripts\qa\run_qa.bat`. Windows validation pending. See `docs/qa/FINAL_STABILITY_183766.md`.

# v1.8.37.6.5.6 — Comparison Engine Full Pack

Bounded in-process normalization caches; reference field membership reuse; flexible PDF word-center reuse and inline-label regex reuse. Profiling retained. Focused tests: 44 passed, 12 skipped. Synthetic normalization microbenchmark only; Windows and end-to-end benchmark pending. Run `scripts\qa\run_comparison_benchmark.bat` with the project Python environment active.

# v1.8.37.6.4.17 — Performance Benchmarking

Run `scripts\qa\run_benchmark.bat --repeats 10` for synthetic engine timings and `scripts\qa\run_qa.bat` for regression tests. Results are written to benchmark_results.json. Windows GUI, CPU and process RAM require separate measurement. Fixed list-anchor sorting in Meratus export; updated obsolete layout schema assertion to v5; included optimization tests in QA runner.

# DocMatch v1.8.37.5.4
**Project Structure Refactoring & Cleanup** — aplikasi desktop pemeriksaan dan koreksi dokumen, 100% offline saat digunakan.

## Mulai cepat (Windows)
1. Ekstrak ZIP source ke folder BARU, misalnya `D:\\DocMatch_183754`. Jangan menimpa folder lama.
2. Ekstrak ZIP `Runtime_Tesseract`, `Runtime_Python` dan (opsional) `Tools_Research` ke root yang sama. Alternatif: ekstrak arsip asli, kemudian `python scripts/maintenance/copy_runtime.py "D:\\DocMatch_Lama"`. Script menolak menimpa file berbeda.
3. Buat ulang virtual environment menggunakan Python yang kompatibel dengan dependensi Anda:
   ```cmd
   py -3 -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
   Instalasi dependensi membutuhkan akses paket/wheel lokal atau internet. Penggunaan aplikasi tetap offline. Runtime Python 3.12 bawaan bukan environment aplikasi siap pakai.
4. Jalankan `scripts\qa\run_patcher.bat`. Untuk langsung membuka Pemeriksaan: `.venv\Scripts\python.exe docmatch.py --inspection`.
5. Untuk QA: `.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`, lalu `scripts\qa\run_qa.bat`.
6. Untuk build portable: `build_portable.bat`. Build memerlukan Windows, Tesseract, PyInstaller dan dependensi. Jalankan `python scripts/maintenance/preflight.py --imports` dari environment yang sudah lengkap.

## Navigasi developer
- `src/docmatch_app/ui/` — Patcher, Pemeriksaan, Template Manager.
- `src/docmatch_app/core/` — pembandingan dan ekstraksi.
- `src/docmatch_app/carriers/` — modul khusus carrier yang sudah terpisah.
- `src/docmatch_app/templates/` — katalog, deteksi, validasi dan lifecycle.
- `src/docmatch_app/annotations/` — layout, garis, textbox, marker, ceklis.
- `src/docmatch_app/documents/` — pembacaan referensi, Excel, Word.
- `src/docmatch_app/ocr/` — OCR dan proteksi area.
- `tests/` — suite aktif, helper dan fixture; flat sementara karena helper lintas tes.
- `scripts/` — build, QA dan maintenance.
- `archive/` — kode/test lama yang tidak aktif. Jangan jalankan sebagai aplikasi.

Baca `docs/developer/PROJECT_STRUCTURE.md`, `docs/developer/FILE_MAP.md`, `docs/developer/MAINTENANCE.md` dan `docs/qa/QA_REPORT.md`.
Data pengguna tetap di lokasi lama `Documents/DocMatch`; snapshot yang ada dalam arsip asli dipisahkan dari source. Jangan mengganti katalog aktif tanpa backup.

## Batas versi ini
Tidak ada perubahan algoritma pembandingan, ekstraksi atau anotasi yang disengaja. File utama dipindahkan, belum dipecah menjadi service/step. Maersk dan ONE masih di `waybill_rules.py`. Windows GUI, OCR Windows dan EXE belum diverifikasi di lingkungan Linux. Bukan stable release.


### v1.8.37.6.2
See `docs/qa/PERFORMANCE_OPTIMIZATION_183762.md` for cache limits and benchmark. No new dependencies.

### Meratus leader style (v1.8.37.6.4.16)
In Correction Preview, enable Anotasi Langsung and select Hybrid or Curved. The preference persists across launches and is shared by PDF export. Other carriers are unchanged.


### Incremental rendering v1.8.37.6.4.16
Unchanged inline preview pages reuse cached vector PDF and layout metadata. Changed pages are recomputed; final PDF assembly and GUI rasterization still run. Export is not cached.

## v1.8.37.6.5.1 — Comparison Engine Profiling
Opt-in aggregate timing for comparison, extraction, profile detection, normalization, mapping and worker execution. Run scripts\qa\run_performance.bat; reports in performance_reports. Timings are inclusive and may overlap. No comparison rules changed. Focused tests: 4 passed; Windows QA pending.

Full regression final: 568 passed, 9 failed, 178 skipped, 121.87 s. Failures:
- tests.test_export_match_checks_183631::test_both_styles_follow_switch_and_verified_fields
- tests.test_inline_editable_reference_183610::test_on_editor_reuses_off_override_and_preserves_all_characters
- tests.test_manual_inline_drag_183612::test_gui_wiring_and_persistent_mode_source
- tests.test_meratus_dense_183649::test_meratus_bl_dense_cards
- tests.test_meratus_reference_detection::test_letter_that_mentions_meratus_is_still_a_flexible_reference
- tests.test_one_inline_183618::test_one_shipper_prefers_upper_reference_space
- tests.test_ordered_right_lane_183613::test_correction_lane_is_strictly_top_to_bottom_independent_of_input_order
- tests.test_ordered_right_lane_183613::test_agent_is_not_cargo_but_is_retained_separately
- tests.test_precise_strike_183636::test_worker_serializes_comparison_pairs

### v1.8.38.1.8 QA build
Run scripts\qa\run_release_validation.bat, scripts\qa\run_full_regression.bat and scripts\qa\run_release_gate.bat. Windows UAT and Stage 2 synchronization remain pending.
