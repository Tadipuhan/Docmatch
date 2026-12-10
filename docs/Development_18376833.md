# v1.8.37.6.8.3.3 — Universal Regional OCR

## Implementation report
Visual Field Editor menyediakan checkbox OCR offline (default nonaktif). Saat diaktifkan, region gambar tanpa teks, glyph tidak dikenal/belum terverifikasi, atau decoder gagal dapat dibaca dengan Tesseract. Native text yang terbaca dipertahankan. OCR memakai grayscale, 300 DPI (dibatasi 16 juta piksel oleh helper lama), PSM 6, bahasa eng, timeout 45 detik per region. Anotasi PDF tidak ikut dirasterisasi. Hasil kandidat dan confidence ditampilkan, tetapi status ocr_review tidak dianggap read. Koordinat OCR belum diteruskan. Template Validation, Comparison dan Annotation Preview tetap memakai jalur lama. Tidak ada dependency baru; runtime Tesseract dan eng.traineddata tetap diperlukan. OCR berjalan sinkron di editor; UI dapat menunggu hingga proses selesai. Belum ada cache OCR regional atau batas waktu total lintas region.

## Testing report
Targeted pytest: 22 passed, 4 skipped, 1.07 s. Pengujian scan sintetis menggunakan Tesseract aktual di Linux, dengan teks di luar region tidak ikut terbaca. Pengujian fallback glyph menggunakan mock, bukan PDF Type3 aktual. GUI Windows, full regression, performa perangkat i5/8 GB dan akurasi SWB aktual belum diverifikasi.
