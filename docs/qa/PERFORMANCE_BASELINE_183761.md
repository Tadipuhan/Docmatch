# DocMatch v1.8.37.6.1 — Performance Profiling & Baseline

Normal mode: run_patcher.bat. Profiling is opt-in; disabled wrappers return original functions.
Install optional memory reporting: python -m pip install -r requirements-performance.txt
Run run_performance_baseline.bat --repeat 5 for bundled ANL fixtures.
Run run_performance.bat, open documents, compare, toggle annotations, export and close normally.
Reports are in performance_reports/. Separate worker processes have separate reports.
No PDF text, document filenames or arguments are recorded. Timings are inclusive and nested;
do not sum them. CPU is process-wide and excludes external Tesseract child CPU.
RSS is a snapshot at report time, not peak; Windows peak working set is included if available.
Reports on abnormal termination may be missing. Startup timing excludes imports before the profiler
and GUI main timing includes the event loop, so it is not time-to-first-window.
No UI heartbeat/freeze metric yet. No optimization or cache changes in this release.

Local Linux fixture baseline (5 repeats): first 93.04 ms, median 77.81 ms.
Flexible extraction: 10 calls, 345.60 ms inclusive; comparison: 5 calls, 414.51 ms inclusive.
RSS at report: 132608000 bytes. Not representative of Windows i5/8GB or real OCR workloads.
See baseline_183761.json. Full suite timed out; focused suite and GUI-independent tests only.
PySide6 and xlrd unavailable in this environment; Windows GUI/OCR/build not verified.
