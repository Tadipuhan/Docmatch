# Struktur proyek dan batas modul

## Arsitektur tahap 1
DocMatch tetap satu aplikasi PySide6 (modular monolith). Source menggunakan package `docmatch_app`, bukan import modul flat. Root `docmatch.py` mempertahankan cara menjalankan aplikasi dan jalur worker. Saat import `docmatch`, modul implementasi yang sama dikembalikan agar tidak ada dua state global.

| Folder | Tanggung jawab saat ini |
|---|---|
| app | Resolusi path source/frozen dan runtime LibreOffice |
| ui/patcher | Launcher, animasi, navigasi |
| ui/inspection | Window, PDF viewer, preview, hybrid validation; masih mengandung logika proses |
| ui/template_manager | Workspace dan editor template |
| ui/widgets, ui/dialogs | State layout dan editor umum |
| core/comparison | Rules, Waybill, cross-carrier |
| core/extraction | Ekstraksi area visual |
| carriers | Modul khusus ANL/CNC/CMA, Evergreen, GSL, MSC, Meratus, custom |
| templates | Catalog, detection, integration, lifecycle, reusability, validation, settings |
| annotations | Callouts, layout, marker, ceklis, coretan |
| documents | Referensi fleksibel, SI/PL, Excel, Word |
| ocr | Tesseract, region recovery, guard |
| services | Penamaan ekspor dan preview anotasi |
| storage | Penyimpanan sesi |
| utils | Normalisasi teks |

`inspection_main.py` masih memuat Window dan fungsi ekspor. `waybill_rules.py` masih memuat logika Maersk/ONE dan aturan lintas carrier. `hybrid_validation.py` dan `legacy_v01.py` masih memiliki tanggung jawab campuran. Pemecahan class/fungsi dan arah dependensi yang lebih ketat adalah tahap .5.5 dan .5.6, bukan perubahan tersembunyi di versi ini.

## Jalur data dan runtime
- Aset: root `assets/` saat source; `_MEIPASS/assets` saat frozen.
- OCR: `runtime/tesseract` saat source; `_internal/tesseract` saat frozen; fallback lama masih tersedia.
- Worker: `scripts/worker.py --worker MANIFEST` saat source; `DocMatch.exe --inline-worker MANIFEST` saat frozen.
- Data template aktif: `Path.home()/Documents/DocMatch/templates/catalog.json` (tidak diubah).
- Alias, autosave dan sesi tetap menggunakan lokasi lama. Snapshot dari root arsip asli tidak otomatis dipasang.
- Tidak ada database/server baru.

## Aturan pengembangan
Gunakan import absolut `from docmatch_app.<group>.<module> import ...`. Jangan memasukkan folder individual ke sys.path. Jalankan dari checkout source; `pyproject.toml` digunakan untuk metadata dan konfigurasi pytest, bukan jaminan distribusi wheel standalone dengan aset/runtime. Jangan pindahkan file runtime secara manual tanpa memperbarui path build. Jangan gunakan kode archive sebagai dependensi aplikasi.
