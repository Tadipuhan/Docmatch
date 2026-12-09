# v1.8.37.6.6 — Final Performance & Stability (RC)

Atomic comparison worker result publication; repeated ANL fixture benchmark and release validation checklist. Run `run_final_stability.bat --repeats 20` and `run_qa.bat`. Windows validation pending. See `docs/qa/FINAL_STABILITY_183766.md`.

# v1.8.37.6.5.6 — Comparison Engine Full Pack

Bounded in-process normalization caches; reference field membership reuse; flexible PDF word-center reuse and inline-label regex reuse. Profiling retained. Focused tests: 44 passed, 12 skipped. Synthetic normalization microbenchmark only; Windows and end-to-end benchmark pending. Run `run_comparison_benchmark.bat` with the project Python environment active.

# v1.8.37.6.4.17 — Performance Benchmarking

Run `run_benchmark.bat --repeats 10` for synthetic engine timings and `run_qa.bat` for regression tests. Results are written to benchmark_results.json. Windows GUI, CPU and process RAM require separate measurement. Fixed list-anchor sorting in Meratus export; updated obsolete layout schema assertion to v5; included optimization tests in QA runner.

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
4. Jalankan `run_patcher.bat`. Untuk langsung membuka Pemeriksaan: `.venv\Scripts\python.exe docmatch.py --inspection`.
5. Untuk QA: `.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`, lalu `run_qa.bat`.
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
Opt-in aggregate timing for comparison, extraction, profile detection, normalization, mapping and worker execution. Run run_performance.bat; reports in performance_reports. Timings are inclusive and may overlap. No comparison rules changed. Focused tests: 4 passed; Windows QA pending.
