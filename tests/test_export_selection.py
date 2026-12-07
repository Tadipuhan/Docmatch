import unittest
from archive.legacy.docmatch_export_selection import (
    ExportSelectionError,
    filter_export_sections,
    filter_parameter_rows,
    snapshot_checked_parameters,
)


class FakeBooleanVar:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class TestExportSelection(unittest.TestCase):
    def setUp(self):
        self.vars = {
            "shipper": FakeBooleanVar(True),
            "consignee": FakeBooleanVar(False),
            "notify_party": FakeBooleanVar(True),
            "port_of_loading": FakeBooleanVar(False),
        }
        self.data = [
            {"parameter_id": "shipper", "value": "A"},
            {"parameter_id": "consignee", "value": "B"},
            {"parameter_id": "notify_party", "value": "C"},
            {"parameter_id": "port_of_loading", "value": "D"},
        ]

    def test_only_checked_items(self):
        s = snapshot_checked_parameters(self.vars)
        self.assertEqual(s.ids, frozenset({"shipper", "notify_party"}))
        got = filter_parameter_rows(
            self.data, s, parameter_id_of=lambda row: row["parameter_id"],
            section_name="catatan"
        )
        self.assertEqual([x["value"] for x in got], ["A", "C"])
        self.assertEqual(len(self.data), 4)  # hasil asli tidak dimutasi

    def test_checkbox_state_read_at_export_time(self):
        self.vars["shipper"].value = False
        self.vars["consignee"].value = True
        s = snapshot_checked_parameters(self.vars)
        self.assertEqual(s.ids, frozenset({"consignee", "notify_party"}))

    def test_all_sections_same_filter(self):
        s, out = filter_export_sections(
            checkboxes=self.vars,
            sections={"hasil_banding": self.data, "catatan": self.data,
                      "anotasi": self.data},
            parameter_id_of={name: (lambda row: row["parameter_id"])
                             for name in ("hasil_banding", "catatan", "anotasi")},
        )
        self.assertEqual(s.count, 2)
        for name in out:
            self.assertEqual([r["parameter_id"] for r in out[name]],
                             ["shipper", "notify_party"])

    def test_no_checked_parameters_must_not_default_to_all(self):
        for var in self.vars.values():
            var.value = False
        with self.assertRaisesRegex(ExportSelectionError, "Tidak ada parameter"):
            snapshot_checked_parameters(self.vars)

    def test_missing_checkbox_state_must_not_default_to_all(self):
        with self.assertRaises(ExportSelectionError):
            snapshot_checked_parameters({})

    def test_untagged_annotation_blocks_export(self):
        s = snapshot_checked_parameters(self.vars)
        with self.assertRaisesRegex(ExportSelectionError, "parameter_id"):
            filter_parameter_rows([{"value": "annotation tanpa id"}], s,
                                  parameter_id_of=lambda x: x["parameter_id"],
                                  section_name="anotasi")

    def test_missing_extractor_blocks_export(self):
        with self.assertRaises(ExportSelectionError):
            filter_export_sections(
                checkboxes=self.vars,
                sections={"catatan": self.data, "anotasi": self.data},
                parameter_id_of={"catatan": lambda x: x["parameter_id"]},
            )

    def test_false_text_is_false(self):
        s = snapshot_checked_parameters({"A": "false", "B": "true"})
        self.assertEqual(s.ids, frozenset({"b"}))

    def test_duplicate_after_normalization_blocks_export(self):
        with self.assertRaises(ExportSelectionError):
            snapshot_checked_parameters({"Shipper": True, "shipper": False})


if __name__ == "__main__":
    unittest.main()
