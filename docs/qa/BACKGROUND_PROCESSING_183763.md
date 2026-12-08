# v1.8.37.6.3 — Background Waybill comparison
Waybill compare_waybills runs in a separate process via QProcess, with a modal
indeterminate progress dialog. Cancellation discards results after completion;
the 10-minute timeout kills the worker (child OCR processes may outlive it).
PDF preparation, template selection, supplemental claims, rendering and general
comparison remain synchronous. No widgets are accessed by the worker.
Diagnostics and matched locations are transferred with the result. Internal
pickle IPC is confined to a temporary directory created by the application;
never supply external pickle files. Each comparison starts a fresh process:
in-memory extraction/OCR caches are not reused across comparisons.
Windows GUI, frozen build, GSL OCR and close/cancel behavior require validation.
