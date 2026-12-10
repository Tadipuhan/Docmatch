# 1.8.37.6.8.3.9 — Hybrid Extraction Regression Testing

Baseline 6.8.3.8 full suite: 549 passed, 9 failed, 178 skipped (97.69 s). Linux, offscreen Qt setting; Windows UAT pending. Targeted 6.8.3.9: 36 passed, 701 deselected (1.72 s). Additional overlapping carrier/preview subset: 13 passed (1.76 s). New real OCR hybrid test verifies exact value, crop isolation, mapped words, cache consistency, review gate and source serialization with no_new_id=True. No production engine changes.

## Baseline failures (not fixed)
- tests.test_correction_markers::test_pdf_export_has_no_connectors
- tests.test_export_match_checks_183631::test_both_styles_follow_switch_and_verified_fields
- tests.test_inline_editable_reference_183610::test_on_editor_reuses_off_override_and_preserves_all_characters
- tests.test_meratus_dense_183649::test_meratus_bl_dense_cards
- tests.test_meratus_reference_detection::test_letter_that_mentions_meratus_is_still_a_flexible_reference
- tests.test_one_inline_183618::test_one_shipper_prefers_upper_reference_space
- tests.test_ordered_right_lane_183613::test_correction_lane_is_strictly_top_to_bottom_independent_of_input_order
- tests.test_ordered_right_lane_183613::test_agent_is_not_cargo_but_is_retained_separately
- tests.test_review_navigation_source::test_notes_export_remains_non_destructive

## Release gate
HOLD: reconcile baseline failures, run Windows full regression, validate actual Type3 and scanned SWB, measure RSS/CPU, integrate production safety gate. Skips are not passes. Run run_hybrid_regression.bat and run_full_regression.bat. XML reports in docs/qa.
