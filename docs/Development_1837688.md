# v1.8.37.6.8.8 — Regression Testing & Template Validation
Baseline: v1.8.37.6.8.7.
Single-sample evidence now checks template ID, fingerprint, complete rows, expected strings, zero errors/reviews and preview. Hardlink alias output is rejected before rendering.
Targeted regression: 110 passed, 4 skipped, 641 deselected, 5.39 s.
Run run_release_validation.bat and run_full_regression.bat on Windows.
Production multi-region selection and independent positioning remain unintegrated; no stable release certification. No new dependencies. Reports are local session evidence, not cryptographic attestations.

Full regression final: 568 passed, 9 failed, 178 skipped, 121.87 s. Failures:
- tests.test_export_match_checks_183631::test_both_styles_follow_switch_and_verified_fields
- tests.test_inline_editable_reference_183610::test_on_editor_reuses_off_override_and_preserves_all_characters
- tests.test_manual_inline_drag_183612::test_gui_wiring_and_persistent_mode_source
- tests.test_meratus_dense_183649::test_meratus_bl_dense_cards
- tests.test_meratus_reference_detection::test_letter_that_mentions_meratus_is_still_a_flexible_reference
- tests.test_one_inline_183618::test_one_shipper_prefers_upper_reference_space
- tests.test_ordered_right_lane_183613::test_correction_lane_is_strictly_top_to_bottom_independent_of_input_order
- tests.test_ordered_right_lane_183613::test_agent_is_not_cargo_but_is_retained_separately
- tests.test_precise_strike_183636::test_worker_serializes_comparison_pairs
