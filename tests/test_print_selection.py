import json
from pathlib import Path
import tempfile
import unittest

from bes_labels.layout import SheetLayout
from bes_labels.models import Label, Project, Sheet, Template
from bes_labels.patch_csv import labels_from_patch, selected_rows
from bes_labels.pdf_export import export_pdf
from bes_labels.storage import load_project, save_project


class PrintSelectionTests(unittest.TestCase):
    def test_unchecked_rows_do_not_take_sheet_positions(self):
        template = Template()
        a = Label.from_text(template, ["A"], 2)
        b = Label.from_text(template, ["B"], 100)
        b.print_enabled = False
        c = Label.from_text(template, ["C"], 2)
        project = Project(template, Sheet(skip_cells=2), [a, b, c])
        layout = SheetLayout(project)
        self.assertEqual(layout.total, 4)
        self.assertEqual(layout.page_count, 1)
        self.assertEqual(list(layout.placements(0)), [
            (a, 60, 10), (a, 85, 10), (c, 110, 10), (c, 135, 10)])
        self.assertEqual(len(project.labels), 3)

    def test_empty_selection_has_no_print_pages(self):
        project = Project()
        label = Label.from_text(project.template, ["A"])
        label.print_enabled = False
        project.labels.append(label)
        self.assertEqual(SheetLayout(project).page_count, 0)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "Select at least one label"):
                export_pdf(Path(tmp) / "labels.pdf", project)

    def test_saved_print_selection_and_old_projects(self):
        project = Project()
        label = Label.from_text(project.template, ["A"])
        label.print_enabled = False
        project.labels.append(label)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "project.json"
            save_project(path, project)
            self.assertEqual(load_project(path), project)
            data = json.loads(path.read_text(encoding="utf-8"))
            del data["labels"][0]["print_enabled"]
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertTrue(load_project(path).labels[0].print_enabled)

    def test_multiple_categories_keep_original_order(self):
        def row(category, source, status="PLANNED"):
            return {"category": category, "source": source, "destination": "PP",
                    "purpose": "TEST", "detail": "", "status": status, "notes": ""}
        rows = [row("A", "A1"), row("B", "B1"), row("C", "C1"),
                row("A", "A2"), row("C", "C2", "UNASSIGNED")]
        selected = selected_rows(rows, ["C", "A"])
        self.assertEqual([r["source"] for r in selected], ["A1", "C1", "A2"])
        self.assertEqual(selected_rows(rows, []), [])
        labels = labels_from_patch(rows, Template(), ["C", "A"])
        self.assertEqual([l.lines[0].text for l in labels], ["A1", "C1", "A2"])
        self.assertTrue(all(l.print_enabled and l.quantity == 2 for l in labels))
