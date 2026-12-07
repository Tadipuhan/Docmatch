# Panduan maintenance developer

## Prosedur perubahan
1. Buat branch Git, catat versi dan baseline QA.
2. Cari modul di FILE_MAP.md. Ubah hanya bagian yang relevan.
3. Jalankan tes terfokus, lalu `python -m pytest -q tests`.
4. Bandingkan kegagalan dengan QA_REPORT.md. Jangan menghapus tes gagal untuk mengejar angka lulus.
5. Uji Windows dengan dokumen asli anonim untuk semua carrier, kedua mode anotasi, ceklis manual, pemilihan parameter, preview, ekspor, dan sesi.
6. Jalankan build portable, uji EXE di komputer tanpa Python dan tanpa internet. Distribusikan seluruh folder `dist/DocMatch`, bukan EXE saja.

## Pemecahan masalah
| Gejala | Lokasi awal |
|---|---|
| Patcher / hover | ui/patcher/launcher.py |
| Padding, navigasi Pemeriksaan | ui/inspection/inspection_main.py |
| Template Manager | ui/template_manager/template_workspace.py |
| Custom shipping | carriers/custom/custom_shipping.py dan templates/ |
| PDF tidak terbaca | core/comparison/waybill_rules.py, carriers/ |
| OCR GSL | ocr/gsl_ocr.py, runtime/tesseract |
| Textbox/garis/stabilo | annotations/ dan ui/inspection/correction_preview.py |
| Ekspor PDF | ui/inspection/inspection_main.py, annotations/ |
| Katalog/validasi | templates/ |
| Sesi | storage/session_store.py |
| Build | scripts/build/, packaging/ |

## Data pengguna
Backup `Documents/DocMatch` sebelum update. Jangan menimpa katalog aktif. Arsip snapshot berisi `autosave.dmjson` dan `templates/catalog.json` dari arsip asli; bisa berisi data dokumen. Simpan secara privat. Restore hanya jika memang diperlukan, setelah backup dan verifikasi bahwa katalog yang dipilih benar. Autosave bisa merujuk path PDF lama; pilih ulang PDF bila diperlukan.

## Roadmap
.5.5: pemisahan core dan carrier (termasuk ONE/Maersk); .5.6: UI/service; .5.7: packaging dan handover; .6: performance; .38.0: stable. Jangan menggabungkan perubahan algoritma dan relokasi dalam satu commit besar.
