# v1.8.37.6.8.7 — Preview & Export Synchronization

Shared render snapshot for inline preview worker and inline PDF export.
Preserves complete group geometry, selected findings, manual notes, normalized match checks, manual layouts and protected regions. No new dependencies.
QA: 47 passed, 701 deselected, 2.69 s (targeted). Synthetic worker/direct raster parity and source byte preservation.
Limitations: production grouping remains per page/field; template instance offsets and per-region selection are not integrated. OFF remains existing writer. Full regression and Windows GUI not run. Six inherited technical debt items remain; source-contract tests outside targeted suite not revalidated. Snapshot captured separately at each render/export; not a frozen preview export.
