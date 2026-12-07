# Pemetaan file lama ke baru

| File lama | Lokasi baru |
|---|---|
| `anl_form.py` | `src/docmatch_app/carriers/anl_cnc_cma/anl_form.py` |
| `anl_semantics.py` | `src/docmatch_app/carriers/anl_cnc_cma/anl_semantics.py` |
| `annotation_editor.py` | `src/docmatch_app/ui/template_manager/annotation_editor.py` |
| `annotation_layout_engine.py` | `src/docmatch_app/annotations/annotation_layout_engine.py` |
| `annotation_preview.py` | `src/docmatch_app/services/annotation_preview.py` |
| `annotation_settings.py` | `src/docmatch_app/templates/annotation_settings.py` |
| `comparison_editor.py` | `src/docmatch_app/ui/template_manager/comparison_editor.py` |
| `comparison_settings.py` | `src/docmatch_app/templates/comparison_settings.py` |
| `correction_markers.py` | `src/docmatch_app/annotations/correction_markers.py` |
| `correction_note_layout.py` | `src/docmatch_app/annotations/correction_note_layout.py` |
| `correction_preview.py` | `src/docmatch_app/ui/inspection/correction_preview.py` |
| `cross_carrier.py` | `src/docmatch_app/core/comparison/cross_carrier.py` |
| `custom_shipping.py` | `src/docmatch_app/carriers/custom/custom_shipping.py` |
| `docmatch.py` | `src/docmatch_app/ui/inspection/inspection_main.py` |
| `editor.py` | `src/docmatch_app/ui/dialogs/editor.py` |
| `evergreen_form.py` | `src/docmatch_app/carriers/evergreen/evergreen_form.py` |
| `evergreen_glyph_table.py` | `src/docmatch_app/carriers/evergreen/evergreen_glyph_table.py` |
| `export_naming.py` | `src/docmatch_app/services/export_naming.py` |
| `flexible_reference.py` | `src/docmatch_app/documents/references/flexible_reference.py` |
| `gsl_font_recovery.py` | `src/docmatch_app/carriers/gsl/gsl_font_recovery.py` |
| `gsl_glyph_table.py` | `src/docmatch_app/carriers/gsl/gsl_glyph_table.py` |
| `gsl_layout.py` | `src/docmatch_app/carriers/gsl/gsl_layout.py` |
| `gsl_ocr.py` | `src/docmatch_app/ocr/gsl_ocr.py` |
| `hybrid_validation.py` | `src/docmatch_app/ui/inspection/hybrid_validation.py` |
| `inline_correction_callouts.py` | `src/docmatch_app/annotations/inline_correction_callouts.py` |
| `launcher.py` | `src/docmatch_app/ui/patcher/launcher.py` |
| `legacy_v01.py` | `src/docmatch_app/documents/word/legacy_v01.py` |
| `manual_inline_selection.py` | `src/docmatch_app/annotations/manual_inline_selection.py` |
| `matched_values.py` | `src/docmatch_app/annotations/matched_values.py` |
| `meratus_visual.py` | `src/docmatch_app/carriers/meratus/meratus_visual.py` |
| `msc_form.py` | `src/docmatch_app/carriers/msc/msc_form.py` |
| `msc_glyph_table.py` | `src/docmatch_app/carriers/msc/msc_glyph_table.py` |
| `multi_validation_editor.py` | `src/docmatch_app/ui/template_manager/multi_validation_editor.py` |
| `pl_si_reference.py` | `src/docmatch_app/documents/references/pl_si_reference.py` |
| `portable_runtime.py` | `src/docmatch_app/app/portable_runtime.py` |
| `reference_note_format.py` | `src/docmatch_app/annotations/reference_note_format.py` |
| `region_guard.py` | `src/docmatch_app/ocr/region_guard.py` |
| `region_ocr_recovery.py` | `src/docmatch_app/ocr/region_ocr_recovery.py` |
| `rules.py` | `src/docmatch_app/core/comparison/rules.py` |
| `selective_strikes.py` | `src/docmatch_app/annotations/selective_strikes.py` |
| `session_store.py` | `src/docmatch_app/storage/session_store.py` |
| `template_catalog.py` | `src/docmatch_app/templates/template_catalog.py` |
| `template_detection.py` | `src/docmatch_app/templates/template_detection.py` |
| `template_integration.py` | `src/docmatch_app/templates/template_integration.py` |
| `template_lifecycle.py` | `src/docmatch_app/templates/template_lifecycle.py` |
| `template_manager.py` | `src/docmatch_app/templates/template_manager.py` |
| `template_multi_validation.py` | `src/docmatch_app/templates/template_multi_validation.py` |
| `template_reusability.py` | `src/docmatch_app/templates/template_reusability.py` |
| `template_validation.py` | `src/docmatch_app/templates/template_validation.py` |
| `template_workspace.py` | `src/docmatch_app/ui/template_manager/template_workspace.py` |
| `textnorm.py` | `src/docmatch_app/utils/textnorm.py` |
| `ui_layout_state.py` | `src/docmatch_app/ui/widgets/ui_layout_state.py` |
| `validation_editor.py` | `src/docmatch_app/ui/template_manager/validation_editor.py` |
| `visual_field_editor.py` | `src/docmatch_app/ui/template_manager/visual_field_editor.py` |
| `visual_field_engine.py` | `src/docmatch_app/core/extraction/visual_field_engine.py` |
| `waybill_rules.py` | `src/docmatch_app/core/comparison/waybill_rules.py` |
| `xls_support.py` | `src/docmatch_app/documents/excel/xls_support.py` |
| `docmatch.py (entry point)` | `docmatch.py` |
| `pack_portable.py` | `scripts/build/pack_portable.py` |
| `preflight.py` | `scripts/maintenance/preflight.py` |
| `build_portable.bat` | `scripts/build/build_portable.bat (root wrapper tetap ada)` |
| `build_portable_windows.ps1` | `scripts/build/build_portable_windows.ps1` |
| `run_qa_*.bat` | `scripts/qa/` |
| `DocMatch.spec` | `packaging/DocMatch.spec (asli di archive/legacy)` |
| `test_*.py` | `tests/ (salinan berbeda di archive/legacy_root_tests)` |
| `fixtures/` | `tests/fixtures/` |
| `tesseract/` | `runtime/tesseract/` |
| `runtime/python312/` | `runtime/python312/` |
| `tools/` | `tools/` |
| `main.py / jalankan.cmd / docmatch_export_selection.py` | `archive/legacy/` |
| `Contoh_*.docx` | `examples/` |
| `Marker_Placement_Smoke_ONE.* / GSL_20_Field_Audit_Sample.json` | `docs/qa/baselines/` |
| `catata_devmod.txt` | `docs/developer/legacy_notes.txt` |
| `README.md lama` | `docs/releases/README_v1.8.37.5.3.md` |
| `autosave.dmjson / templates/catalog.json` | `ZIP snapshot data pengguna terpisah` |
