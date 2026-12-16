# v1.8.38.2.10.1 — Publish & Activation Critical Fix (diagnostic increment)

Baseline v1.8.38.2.10. Release HOLD. No production certification.

## Changes
- Validation report distinguishes extraction readiness and annotation readiness. Uji Extraction Saja is diagnostic only; it cannot create publish evidence. Full validation remains mandatory. Existing selective annotation workflow remains unchanged.
- Save readiness reasons are visible and shown in tooltip. Prompt to commit currently typed reference before validation if it differs from stored reference. Independent reference checking remains mandatory.
- Publish readiness shows missing regions, unsupported parameters, missing proof, built-in or already active status in both modes.
- All 16 root run_*.bat files moved to scripts/qa; working directory resolves to root, sibling calls resolve relative to script. Build launcher not moved. From root: scripts\qa\run_patcher.bat. Existing installations: remove obsolete root copies after backup; do not delete catalog or .venv.
- UAT version updated; new checklist PRODUCTION_UAT_18382101.json. Historical baseline reports retained.

## Verification
See PUBLISH_ACTIVATION_18382101_RESULTS.log. Synthetic PDF full validation -> proof -> activation -> catalog reload tested. Static batch paths tested, not executed on Windows. Valid catalog audit tested; missing catalog evidence still blocks release.

## Remaining
No real user report or Windows reproduction. Full validation still exercises dense annotations and blocks unsafe layouts. Independent production extraction/annotation proofs and normal vs stress test separation not implemented. No full regression rerun; baseline 15 failures and 189 skips remain unresolved. No Windows GUI test in this environment. Do not certify release.
