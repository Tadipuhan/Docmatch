# Arsip legacy — tidak aktif
`legacy/`: main.py adalah entry point aplikasi Manajemen Surat, bukan DocMatch; jalankan.cmd terkait file itu. Patch helper docmatch_export_selection.py tidak diimpor oleh aplikasi aktif, tetapi tes helper tetap dijalankan. Spec asli dipertahankan.
`legacy_root_tests/`: tiga file root berbeda dari versi tests/; salinan tests/ dipilih sebagai aktif.
`legacy_collection_errors/`: tiga file yang sudah gagal collection sebelum perubahan. Lihat QA_REPORT.md; tidak dihapus permanen. Jangan memasukkannya ke suite aktif sampai diperbaiki.
