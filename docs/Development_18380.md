# v1.8.38.0 — Stable Release candidate (HOLD)
Baseline v1.8.37.6.8.8.1. Version metadata updated; production algorithms unchanged.
New run_release_gate.bat checks full regression XML for minimum baseline count (757), errors and skips. This is a conservative evidence check, not certification of report provenance or test coverage.
Inherited root full regression XML archived to avoid confusing it with a new Windows report.
Targeted baseline: 112 passed, 4 skipped, 641 deselected, 6.01 s, before version metadata change.
Inherited full regression: 568 passed, 9 failed, 178 skipped (v6.8.8).
Production multi-region selection and independent positioning remain incomplete; Windows UAT and carrier OCR/Type3 validation pending. No stable certification. No new dependencies.

Final full regression (Linux): 570 passed, 9 failed, 178 skipped, 757 total, 114.92 s. Failures: test_both_styles_follow_switch_and_verified_fields, test_on_editor_reuses_off_override_and_preserves_all_characters, test_gui_wiring_and_persistent_mode_source, test_meratus_bl_dense_cards, test_letter_that_mentions_meratus_is_still_a_flexible_reference, test_one_shipper_prefers_upper_reference_space, test_correction_lane_is_strictly_top_to_bottom_independent_of_input_order, test_agent_is_not_cargo_but_is_retained_separately, test_worker_serializes_comparison_pairs.
