# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all, collect_submodules
from pathlib import Path
ROOT = Path(SPECPATH).resolve().parent

datas = [(str(ROOT / 'assets'), 'assets')]
datas += [(str(ROOT / 'src/docmatch_app/ui/template_studio/studio_chevron.svg'), 'docmatch_app/ui/template_studio')]
binaries = []
hiddenimports = ['docmatch_app.ui.inspection.inspection_main', 'docmatch_app.ui.inspection.correction_preview', 'docmatch_app.ui.inspection.hybrid_validation', 'docmatch_app.ui.patcher.launcher', 'docmatch_app.ui.template_manager.template_workspace', 'docmatch_app.ui.template_manager.annotation_editor', 'docmatch_app.ui.template_manager.comparison_editor', 'docmatch_app.ui.template_manager.visual_field_editor', 'docmatch_app.ui.template_manager.validation_editor', 'docmatch_app.ui.template_manager.multi_validation_editor', 'docmatch_app.ui.widgets.ui_layout_state', 'docmatch_app.ui.dialogs.editor', 'docmatch_app.core.comparison.rules', 'docmatch_app.core.comparison.waybill_rules', 'docmatch_app.core.comparison.cross_carrier', 'docmatch_app.core.extraction.visual_field_engine', 'docmatch_app.carriers.anl_cnc_cma.anl_form', 'docmatch_app.carriers.anl_cnc_cma.anl_semantics', 'docmatch_app.carriers.evergreen.evergreen_form', 'docmatch_app.carriers.evergreen.evergreen_glyph_table', 'docmatch_app.carriers.gsl.gsl_layout', 'docmatch_app.carriers.gsl.gsl_font_recovery', 'docmatch_app.carriers.gsl.gsl_glyph_table', 'docmatch_app.carriers.msc.msc_form', 'docmatch_app.carriers.msc.msc_glyph_table', 'docmatch_app.carriers.meratus.meratus_visual', 'docmatch_app.carriers.custom.custom_shipping', 'docmatch_app.templates.template_catalog', 'docmatch_app.templates.template_detection', 'docmatch_app.templates.template_integration', 'docmatch_app.templates.template_lifecycle', 'docmatch_app.templates.template_reusability', 'docmatch_app.templates.template_validation', 'docmatch_app.templates.template_multi_validation', 'docmatch_app.templates.template_manager', 'docmatch_app.templates.comparison_settings', 'docmatch_app.templates.annotation_settings', 'docmatch_app.annotations.annotation_layout_engine', 'docmatch_app.annotations.inline_correction_callouts', 'docmatch_app.annotations.correction_markers', 'docmatch_app.annotations.correction_note_layout', 'docmatch_app.annotations.manual_inline_selection', 'docmatch_app.annotations.matched_values', 'docmatch_app.annotations.selective_strikes', 'docmatch_app.annotations.reference_note_format', 'docmatch_app.documents.references.flexible_reference', 'docmatch_app.documents.references.pl_si_reference', 'docmatch_app.documents.excel.xls_support', 'docmatch_app.documents.word.legacy_v01', 'docmatch_app.ocr.gsl_ocr', 'docmatch_app.ocr.region_ocr_recovery', 'docmatch_app.ocr.region_guard', 'docmatch_app.services.export_naming', 'docmatch_app.services.annotation_preview', 'docmatch_app.storage.session_store', 'docmatch_app.app.portable_runtime', 'docmatch_app.utils.textnorm', 'docmatch_app.app.paths', 'xlrd']
tmp_ret = collect_all('pymupdf')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    [str(ROOT / 'docmatch.py')],
    pathex=[str(ROOT / "src")],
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
    icon=[str(ROOT / 'assets/docmatch.ico')],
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
