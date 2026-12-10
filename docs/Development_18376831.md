# v1.8.37.6.8.3.1 — Document & Region Detection

Implementasi: diagnostik read-only per region dan API klasifikasi dokumen; bukti native words, glyph mencurigakan, Type3 tingkat halaman dan overlap gambar. Visual Field Editor menampilkan jenis dan rekomendasi; preview region mengembalikan region_detection. Status ekstraksi dan parser lama tidak diubah. Cache bukti per halaman menggunakan cache sesi yang sudah ada.

Pengujian terarah: 15 passed, 4 skipped, 1.00 s. Pengujian Type3 menggunakan bukti sintetis, bukan PDF Type3 aktual. GUI Windows dan full regression belum diuji. OCR dan recovery baru belum dijalankan. Ambang overlap gambar 5% merupakan heuristik, bukan confidence; logo, hidden text, vector outlines dan glyph salah yang tampak normal dapat menyebabkan klasifikasi tidak tepat. Tidak ada library baru.
