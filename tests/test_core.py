from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from bes_labels.bes_inventory import import_inventory
from bes_labels.csv_data import csv_columns, export_csv, import_csv
from bes_labels.layout import PT, SheetLayout
from bes_labels.models import Label, Line, PAPER, Project, Sheet, Template
from bes_labels.pdf_export import export_pdf, label_pdf
from bes_labels.render import fit_text
from bes_labels.storage import load_project, load_template, save_project, save_template


class LayoutTests(unittest.TestCase):
    def test_default_geometry_and_capacity(self):
        project = Project()
        template = project.template
        self.assertEqual((template.width, template.height, template.printed_height,
                          template.wrap, template.lines, template.copies), (25, 30, 15, 15, 3, 2))
        self.assertEqual((project.sheet.width, project.sheet.height), PAPER["US Letter"])
        grid = SheetLayout(project)
        self.assertEqual((grid.columns, grid.rows, grid.capacity), (7, 8, 56))

    def test_exact_fit_with_gaps_and_asymmetric_margins(self):
        sheet = Sheet(62, 70, 2, 3, 4, 5, 7, 1)
        project = Project(sheet=sheet)
        self.assertEqual(SheetLayout(project).capacity, 4)
        project.sheet.width -= 0.01
        self.assertEqual(SheetLayout(project).capacity, 2)

    def test_pagination_and_quantities(self):
        template = Template()
        first = Label.from_text(template, ["first"], 55)
        second = Label.from_text(template, ["second"], 3)
        grid = SheetLayout(Project(template, labels=[first, second]))
        self.assertEqual(grid.page_count, 2)
        page1 = list(grid.placements(0))
        self.assertEqual(len(page1), 56)
        self.assertTrue(all(label is first for label, _, _ in page1[:55]))
        self.assertEqual(page1[-1], (second, 160, 220))
        self.assertEqual(list(grid.placements(1)), [(second, 10, 10), (second, 35, 10)])

    def test_no_fit(self):
        with self.assertRaisesRegex(ValueError, "No labels fit"):
            SheetLayout(Project(sheet=Sheet(width=30)))


class FileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.project = Project()
        self.project.labels = [Label.from_text(self.project.template, ['Switch, "A"', "Café"], 5)]

    def test_csv_round_trip_and_mapping(self):
        path = self.root / "labels.csv"
        export_csv(path, self.project)
        columns = csv_columns(path)
        self.assertEqual(columns, ["line_1", "line_2", "line_3", "quantity"])
        self.assertEqual(import_csv(path, self.project.template, columns[:3], columns[-1]),
                         self.project.labels)
        mapped = import_csv(path, self.project.template, ["line_2", None, "line_1"])
        self.assertEqual(mapped[0].quantity, 2)
        self.assertEqual([line.text for line in mapped[0].lines], ["Café", "", 'Switch, "A"'])

    def test_bad_csv_quantity(self):
        path = self.root / "labels.csv"
        path.write_text("name,qty\nA,0\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "line 2"):
            import_csv(path, self.project.template, ["name", None, None], "qty")

    def test_project_and_template_round_trip(self):
        path = self.root / "project.json"
        self.project.labels[0].lines[0] = Line("custom", 7, False, "Right")
        self.project.sheet.gap_x = 1.5
        save_project(path, self.project)
        self.assertEqual(load_project(path), self.project)
        save_template(path, self.project.template)
        self.assertEqual(load_template(path), self.project.template)

    def test_port_map_omits_unknown_and_duplicates(self):
        checkout = self.root / "office-infrastructure"
        port_map = checkout / "network" / "port-map.md"
        port_map.parent.mkdir(parents=True)
        port_map.write_text(
            "| Switch | Port | Connected device | Device NIC |\n"
            "|---|---|---|---|\n"
            "| Example | Unknown | Unknown | Unknown |\n"
            "| Switch A | te4 | node | eth2 |\n"
            "| Switch A | te4 | node | eth2 |\n",
            encoding="utf-8",
        )
        for source in (port_map, checkout, self.root):
            with self.subTest(source=source):
                labels, skipped = import_inventory(source, self.project.template)
                self.assertEqual(skipped, 2)
                self.assertEqual(labels, [Label.from_text(self.project.template,
                                                        ["Switch A", "te4 / node", "eth2"])])

    def test_vector_letter_geometry(self):
        path = self.root / "labels.pdf"
        self.project.labels[0].quantity = 57
        export_pdf(path, self.project)
        data = path.read_bytes()
        self.assertEqual(data.count(b"/MediaBox [ 0 0 612 792 ]"), 2)
        self.assertIn(b"/PrintScaling /None", data)
        self.assertNotIn(b"/Subtype /Image", data)


class FitTests(unittest.TestCase):
    def test_extreme_lines_fit_without_overlap(self):
        template = Template()
        label = Label([Line("W" * 170, align="Right"),
                       Line("ÅÉgjQ", size=7, bold=False),
                       Line("Third", align="Left")], 1)
        runs = fit_text(label, template)
        self.assertLess(runs[0].size, 1)
        self.assertLessEqual(runs[1].size, 7)
        previous_bottom = template.padding * PT
        for run in runs:
            left, top, right, bottom = run.bounds
            self.assertGreaterEqual(left, template.padding * PT)
            self.assertLessEqual(right, (template.width - template.padding) * PT + 1e-9)
            self.assertGreaterEqual(top, previous_bottom)
            self.assertLessEqual(bottom, (template.printed_height - template.padding) * PT)
            previous_bottom = bottom

    def test_alignment_and_font_sizes(self):
        template = replace(Template(), lines=1)
        label = Label([Line("Test", size=8, align="Left")], 1)
        left, = fit_text(label, template)
        label.lines[0].align = "Right"
        right, = fit_text(label, template)
        self.assertGreater(right.x, left.x)
        self.assertAlmostEqual(right.size, 8, delta=0.01)

    def test_missing_glyph_is_reported(self):
        template = Template()
        with self.assertRaisesRegex(ValueError, "no glyph"):
            fit_text(Label.from_text(template, ["漢"]), template)

    def test_rendered_ink_stays_inside_printed_area(self):
        from PySide6.QtCore import QBuffer, QCoreApplication, QIODevice, QSize
        from PySide6.QtPdf import QPdfDocument

        app = QCoreApplication.instance() or QCoreApplication([])
        template = replace(Template(), guides=False)
        label = Label([Line("WWWWW", align="Left"), Line("ÅÉgjQ"),
                       Line("MMMMM", align="Right")], 1)
        buffer = QBuffer()
        buffer.setData(label_pdf(template, label))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        doc = QPdfDocument(app)
        doc.load(buffer)
        page = doc.pagePointSize(0)
        self.assertAlmostEqual(page.width() / PT, 25, places=3)
        self.assertAlmostEqual(page.height() / PT, 30, places=3)
        # Render at 20 pixels/mm and check actual ink, including descenders.
        image = doc.render(0, QSize(500, 600))
        ink = [(x, y) for y in range(600) for x in range(500)
               if image.pixelColor(x, y).alpha() > 127]
        self.assertTrue(ink)
        self.assertTrue(all(19 <= x <= 480 and 19 <= y <= 280 for x, y in ink))
        for top in (20, 106, 193):
            self.assertTrue(any(top <= y < top + 86 for _, y in ink))
        doc.close()


if __name__ == "__main__":
    unittest.main()
