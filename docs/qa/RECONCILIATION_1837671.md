# Regression Suite Reconciliation 1.8.37.6.7.1

- Public `run_qa.bat` delegates to `run_full_regression.bat`; both discover all active tests.
- Historical curated runner remains for reference.
- ANL_FIELDS imported directly from carrier module.
- Two historical annotation test files preserved unchanged in archive/superseded_tests. Their old sidebar/micro-edit APIs are superseded; coverage equivalence has not been established. Review before release.
- Exact byte duplicate audit: no duplicate active test files. Semantic duplicates not removed.
- Bundled fixture pairs: ANL/CNC/CMA and GSL only. Evergreen, ONE, MSC, Maersk, Meratus and custom have synthetic coverage in active tests, not complete real-document pairs. Do not substitute synthetic PDFs for carrier acceptance.
- Run `run_regression_benchmark.bat --baseline "D:\\DocMatch\\v1.8.37.6.7" --repeats 20 --max-median-regression-pct 15`. Threshold is proposed, not calibrated. Missing baseline or exceeded threshold exits nonzero.
- Stable release requires full Windows QA, review of failures/skips, real carrier UAT, stress testing and portable build validation.

## Actual results
694 cases: 507 passed, 9 failed, 178 skipped. All nine reproduced on baseline. Threshold test passed separately; 695 collected. Benchmark gate failed: GSL +16.72%, ANL -1.74%, both outputs equivalent. Repeat on target host; no algorithm changes. See reconciliation_results.json and logs.
