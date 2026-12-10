# DocMatch v1.8.37.6.8.1 — Universal Template Integration

## Dokumentasi Rutin 002 — Implementation Report
Annotation Layout Editor kini membaca region Visual Field Editor secara otomatis untuk profil custom. Untuk profil bawaan, pengguna dapat memilih mode region melalui checkbox; mode preset tetap default. Region kosong, halaman hilang, glyph tidak dikenal dan region tidak terbaca tidak menghasilkan anotasi yang diklaim valid. Tidak ada perubahan pada gate validasi produksi atau algoritma drag & drop.

Cara penggunaan: buat draft custom, petakan region pada Visual Field Editor, simpan draft, buka Annotation Layout Editor, buka PDF contoh, pilih parameter atau semua parameter, lalu render preview. Periksa status region sebelum menyimpan layout dan lanjutkan Template Validation.

Batasan: native text dan pemulihan Type3 yang sudah didukung; OCR generik baru tidak ditambahkan. Template custom produksi tetap membutuhkan validasi sampel. Multi-annotation dan simulasi coretan belum termasuk.

## Dokumentasi Rutin 003 — Testing Report
Targeted pytest: 29 passed, 2 skipped, 5.84 detik. Pengujian meliputi PDF sintetis custom tanpa validasi, isolasi parser preset, region kosong, perlindungan PDF sumber, mode region profil bawaan, serta regresi custom shipping dan manual positioning. Dua pengujian GUI dilewati karena PySide6 tidak tersedia. Full regression dan UAT Windows belum dilakukan.
