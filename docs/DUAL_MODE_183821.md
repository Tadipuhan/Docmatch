# v1.8.38.2.1 — Dual-Mode Foundation

Baseline: v1.8.38.1.8. Mode chooser from launcher and inspection; Classic retains existing workspace; Simple exposes three task buttons, existing editors, validation and publish. Both views share one workspace, catalog, commit lifecycle and selection. Built-ins remain read-only; editing prompts duplication. No changes to extraction, comparison, annotation or activation engines.

## Verification
- compileall src: passed
- Selected template regression suites: 84 passed, 6 skipped.
- PySide6 unavailable in test environment: GUI not executed; Windows validation pending.
- Existing baseline failures not reconciled; full regression not run.

## Next stages
2.2 Guided Extraction; 2.3 Guided Annotation; 2.4 Selective Validation and independent activation; 2.5 synchronization and regression; subsequent production integration and Windows validation. Current Simple Mode still requires existing full validation and uses existing editor dialogs. Multiple active layouts per carrier not implemented.
