# QA Report — v1.8.37.5.4

## Lingkungan
Linux, Python 3.13.5, PyMuPDF tersedia. PySide6 dan xlrd tidak tersedia. Windows EXE, GUI aktual dan executable Tesseract Windows tidak dijalankan. Beberapa PDF sampel eksternal tidak tersedia. Pengujian dilakukan pada source yang diekstrak dari docmatch.7z, bukan source ZIP sebelumnya.

## Ringkasan
| Suite | Sebelum | Sesudah |
|---|---|---|
| QA terfokus lama (21 file) | 263 lulus, 1 gagal, 15 skip | 264 lulus, 0 gagal, 15 skip |
| Suite luas (3 file collection error dikecualikan) | 490 lulus, 6 gagal, 139 skip | 490 lulus, 6 gagal, 139 skip |
| QA terfokus + 5 tes struktur baru | — | 269 lulus, 0 gagal, 15 skip |

Kegagalan QA terfokus lama terjadi pada helper yang membaca `/mnt/data/docmatch.py` akibat duplikasi test root; setelah konsolidasi dan perbaikan path, tes lulus. Suite luas dijalankan sebelum penambahan lima tes struktur; kelima tes baru diuji bersama QA terfokus. Enam ID kegagalan suite luas identik sebelum dan sesudah. Tidak ada klaim bahwa semua tes lulus.

## Tiga file gagal collection sebelum perubahan
- `test_anl_cnc_fields.py`: regex source lama tidak menemukan grup.
- `test_force_red_on_style_183614.py`: import `INLINE_LAYOUT_STYLE` tidak tersedia.
- `test_targeted_redline_183615.py`: import `minimal_redline_text` tidak tersedia.

Ketiganya dipertahankan tanpa perubahan di `archive/legacy_collection_errors/`; bukan bagian suite aktif. Perlu peninjauan terhadap kontrak fitur yang berlaku.

## Enam kegagalan yang tetap ada
| Tes | Temuan |
|---|---|
| test_export_match_checks_183631::test_both_styles_follow_switch_and_verified_fields | Lebar marker tidak memenuhi ambang tes lama |
| test_meratus_reference_detection::test_letter_that_mentions_meratus_is_still_a_flexible_reference | Value vessel kosong |
| test_one_inline_183618::test_one_shipper_prefers_upper_reference_space | Posisi textbox tidak memenuhi ekspektasi lama |
| test_ordered_right_lane_183613::test_correction_lane_is_strictly_top_to_bottom_independent_of_input_order | Atribut right_lane tidak tersedia |
| test_ordered_right_lane_183613::test_agent_is_not_cargo_but_is_retained_separately | Key auxiliary_sections tidak tersedia |
| test_review_navigation_source::test_notes_export_remains_non_destructive | Assertion source lama tentang show_pdf_page |

Kegagalan ini tidak diperbaiki pada tahap relokasi agar tidak mengubah algoritma. Perlu triase sebelum stable release.

## Verifikasi perubahan
- 57 modul aplikasi dipindahkan. 51 hanya mengalami penyesuaian import; 6 juga mengalami perubahan path, label versi atau entry point.
- Tes struktur memeriksa resolusi aset dari CWD lain, import package, lokasi katalog tetap, dua jalur worker headless dan copy runtime tanpa overwrite.
- 10.366 file runtime/tools disalin dari arsip asli ke tiga ZIP, ukuran file dicocokkan, SHA-256 dicatat, CRC ZIP diverifikasi.
- Snapshot data pengguna dipisahkan. Tidak ada migrasi otomatis.
- `WINDOWS_CHECKLIST.md` belum dijalankan.
