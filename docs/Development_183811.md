# v1.8.38.1.1 — Template Publish & Activation System

Baseline: v1.8.38.0 Release Candidate. Local catalog gains optional active_templates mapping (profile -> draft ID and validation proof digest). One active draft per shipping line. Publish requires existing validation, supported fields and mapped regions. Compatible active draft takes priority; otherwise existing manual validated selection remains. No automatic bypass of PDF checks or confirmation. Deactivation does not delete the draft. Editing, changing validation evidence, deletion and restoration invalidate activation; restored backups require revalidation. Explicit publish/deactivate recorded in history. Catalog writes remain atomic, without cross-process locking. Older application versions do not understand the new catalog key; backup before updating.

## Windows inspection
1. Backup application and local catalog (Documents/DocMatch/templates/catalog.json).
2. Update source while preserving working .venv.
3. Open Template Manager, select validated draft, expand template actions, click Publish & Aktifkan and confirm.
4. Restart application; verify AKTIF PRODUKSI.
5. Menu Pemeriksaan: select matching shipping line, input validated PDF B, check Gunakan Template Manager and compare. Confirm offered template.
6. Deactivate, switch to another validated draft, edit active draft, verify status invalidation and revalidation requirement.
7. Run run_release_validation.bat and run_full_regression.bat.

QA: 114 passed, 4 skipped, 641 deselected in 6.12 s (Linux targeted pytest); 27 passed, 2 skipped in overlapping lifecycle subset. Full regression and Windows GUI not run. Previous baseline 9 failures remain unresolved. No changes to OCR or annotation engine. Next: v1.8.38.1.2 Production Hybrid Extraction Integration.
