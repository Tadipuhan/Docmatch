# Final Performance & Stability — release candidate
Run `run_qa.bat`, `run_benchmark.bat`, `run_comparison_benchmark.bat`, and `run_final_stability.bat --repeats 20` on Windows.
The final stability benchmark uses one ANL fixture pair, compares repeated direct results and one isolated worker result, and reports optional RSS. It does not measure GUI, OCR or child peak RSS.
Before release: test all carrier profiles with representative documents; verify ON/OFF, Hybrid/Curved, export, drag/resize, zoom, repeated sessions, cancellation and worker cleanup. Record CPU, RSS and peak working set for parent and child processes on target hardware. Investigate every skipped or failed test. Verify portable build and dependencies on a clean Windows machine.
Atomic worker publication prevents partial result files on serialization failure; it does not guarantee recovery after forced termination.

Linux QA: initial runner 284 passed, 1 failed (obsolete launcher assertion), 41 skipped in 48.41s. Targeted retest after correction and worker changes: 8 passed, 1 skipped in 9.14s. Full runner not rerun after final changes. Benchmark recorded before stale-result cleanup refinement; no historical speed comparison.
