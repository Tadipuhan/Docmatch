# v1.8.37.6.7.2 — Template Manager Hotfix

- Explicit annotation side takes precedence among safe candidates; fallback remains permitted and is reported in simulation.
- Higher-density preview raster with logical display size preserved.
- Validation dialog displays running status and avoids GUI PDF drawing while worker is active; redraw after completion. Worker remains QThread, not process isolated.
- Independent expected values remain required for passing validation.
- Focused tests: 26 passed, 3 skipped (optional real sample / Qt). Windows and full regression not run. Actual GSL sample from recording unavailable.
- Prior release gates remain unresolved.
