# Production Release Validation — 1.8.38.2.10
Status HOLD until evidence is available. Existing engine and UI unchanged.
1. Back up the local catalog; use a copy for audit.
2. Run `python -m pytest -q --junitxml=full_regression.xml` on Windows.
3. Run `scripts\qa\run_windows_validation.bat --tests --output qa_windows.json --pdf "C:\QA\sample.pdf"`.
4. Copy `PRODUCTION_UAT_1838210.json` to a new file, record reviewer and mark PASS only after actual testing of each check with original documents. Retain screenshots and output PDFs separately.
5. Run `scripts\qa\run_production_release.bat --xml full_regression.xml --windows qa_windows.json --uat uat.json --catalog catalog-copy.json --output release.json`.
HOLD means evidence missing, invalid, or regression not clean. READY_FOR_MANUAL_REVIEW is not certification. Evidence files are self-reported and not cryptographically bound to the build. The existing 806-case minimum is retained; skipped tests block release. Catalog validation is structural only, not a migration or runtime compatibility proof.
