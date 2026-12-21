from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import yaml

from bes_labels.bes_inventory import import_inventory, read_cable_inventory
from bes_labels.models import Template


def endpoint(device, port, kind="interface"):
    return {"device": device, "termination": port, "termination_type": kind}


class CableInventoryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.checkout = Path(folder.name) / "office-infrastructure"
        self.path = self.checkout / "inventory" / "cables.yaml"
        self.path.parent.mkdir(parents=True)
        self.record = {
            "a": endpoint("sw-rack.bes", "Gi1/0/3"),
            "b": endpoint("rack-patch-panel", "3", "front_port"),
            "purpose": "Management", "status": "field_verified",
            "label_lines": ["RACK G03", "PP FRONT 03", "MGMT"],
        }
        self.data = {"schema_version": 1, "label_approval": "pending",
                     "cables": {"network_copper": [self.record], "fiber": [], "power": []}}

    def write(self):
        self.path.write_text(yaml.safe_dump(self.data), encoding="utf-8")

    def test_pending_inventory_is_reviewable_not_printable(self):
        self.write()
        for source in (self.path, self.checkout, self.checkout.parent):
            with self.subTest(source=source):
                self.assertEqual(read_cable_inventory(source), self.data)
                self.assertEqual(import_inventory(source, Template()), ([], 1))

    def test_approved_labels_use_two_copies_and_skip_unverified(self):
        self.data["label_approval"] = "approved"
        rows = self.data["cables"]["network_copper"]
        for changes in ({"status": "needs_verification"},
                        {"b": endpoint("rack-patch-panel", None, "front_port")},
                        {"label_lines": None},
                        {"a": self.record["b"], "b": self.record["a"]}):
            rows.append({**deepcopy(self.record), **changes})
        self.write()
        labels, skipped = import_inventory(self.path, Template(copies=9))
        self.assertEqual(skipped, 4)
        self.assertEqual(len(labels), 1)
        self.assertEqual(labels[0].quantity, 2)
        self.assertEqual([line.text for line in labels[0].lines], self.record["label_lines"])

    def test_yaml_preferred_over_legacy_markdown(self):
        self.write()
        legacy = self.checkout / "network" / "port-map.md"
        legacy.parent.mkdir()
        legacy.write_text("not a valid table", encoding="utf-8")
        self.assertEqual(import_inventory(self.checkout, Template()), ([], 1))

    def test_bad_yaml_is_an_actionable_error(self):
        self.path.write_text("cables: [", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Invalid cable inventory YAML"):
            read_cable_inventory(self.path)

    def test_bad_schema_is_rejected(self):
        self.data["schema_version"] = 2
        self.write()
        with self.assertRaisesRegex(ValueError, "schema version"):
            read_cable_inventory(self.path)


if __name__ == "__main__":
    unittest.main()
