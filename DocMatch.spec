# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('assets', 'assets')]
binaries = []
hiddenimports = ['legacy_v01', 'rules', 'waybill_rules', 'gsl_font_recovery', 'gsl_ocr', 'editor', 'hybrid_validation', 'flexible_reference', 'textnorm', 'gsl_layout', 'gsl_glyph_table', 'region_guard', 'region_ocr_recovery', 'anl_form', 'anl_semantics', 'session_store', 'template_manager', 'correction_note_layout', 'correction_markers', 'correction_preview', 'reference_note_format', 'cross_carrier', 'matched_values', 'xlrd', 'xls_support']
tmp_ret = collect_all('pymupdf')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['docmatch.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='DocMatch',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/docmatch.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='DocMatch',
)
