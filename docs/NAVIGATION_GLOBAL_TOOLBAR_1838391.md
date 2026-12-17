# v1.8.38.3.9.1 — Navigation & Global Toolbar
Baseline: Workspace Layout Foundation Rev05.
Two toolbar rows separate document/view controls from draft actions. Page navigation disables at boundaries; zoom and labels require a loaded PDF; reset requires a dirty draft. Validation and publish availability mirror sidebar controls (publish requires manager path, not proof of validation). Existing publish checks remain authoritative.
Shortcuts: Ctrl+O, Alt+Left/Right, Ctrl+I, Ctrl+Z, Ctrl+Shift+Z, Ctrl+Y. Tooltips and accessible names added. Existing draft safeguards retained. No new dependencies. Fixed two-row layout, not dynamic overflow. Windows GUI and DPI verification pending; PySide6 unavailable here. Phase II blockers unchanged.
