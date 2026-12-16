# v1.8.38.2.5 — Dual-Mode Synchronization & Regression

Both modes share one workspace and catalog. Simple selectors now synchronize by stable IDs, not row indexes. Refresh after classic selection, empty search, restore, archive and successful commits flows through show_template. Mode chooser defaults to current mode; switching clears classic search when necessary and preserves the selected template if available. Signal blockers prevent recursive combo updates. No schema or engine changes. Existing lifecycle invalidates stale proofs and rejects stale catalog writes; this is not cross-process locking.

QA: targeted Linux regression 44 passed, 5 skipped. New catalog regression passed; new GUI regression skipped because PySide6 is unavailable. Windows UAT, full regression, real SWB/BL and production export validation remain pending.
