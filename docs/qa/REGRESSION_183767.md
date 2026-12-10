# v1.8.37.6.7 — Performance Benchmark & Regression Testing

Baseline: v1.8.37.6.6, extracted separately. Use the same Python environment and fixtures.
- `run_regression_benchmark.bat --baseline "C:\\DocMatch_66" --repeats 20`
- `run_regression_benchmark.bat --repeats 100` for repeated engine RSS samples.
- `run_qa.bat` for curated QA, `run_full_regression.bat` for discovery including legacy tests.
- `run_benchmark.bat --repeats 20 --output preview_regression_results.json` for synthetic preview.
- `run_consolidated_report.bat` summarizes available XML and JSON; missing reports are not passes.

Compare median and nearest-rank p95; positive change means slower. No timing threshold is enforced.
The benchmark compares repr hashes with a fixed hash seed in separate processes, not PDF byte equality.
RSS is sampled after calls, not peak or total GUI memory. ANL and GSL fixtures do not cover every carrier.
Full discovery may expose legacy imports/paths left behind by refactoring. Do not suppress these errors
or interpret curated QA as full coverage. Validate Windows GUI, OCR runtime and actual carrier files separately.

Actual Linux run: curated 308 passed, 52 skipped in 67.05s; full discovery stopped at 3 collection errors. Preview benchmark 3 repeats ran concurrently with QA; timings may be affected by contention. Windows validation pending. Baseline engine source unchanged; version labels updated in launcher and template workspace.
