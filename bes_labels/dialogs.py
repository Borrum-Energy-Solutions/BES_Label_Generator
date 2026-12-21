from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QLabel, QLineEdit, QMessageBox, QScrollArea, QSpinBox, QTextBrowser, QHBoxLayout, QPushButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .bes_inventory import endpoint_text
from .models import ALIGNMENTS, FAMILIES, MAX_COPIES, MAX_LINES, PAPER, Sheet, Template
from .validation import validate_sheet, validate_template


class HelpDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("BES Label Generator Help")
        self.resize(660, 600)
        layout = QVBoxLayout(self)
        guide = QTextBrowser()
        guide.setMarkdown(f"""+# How to use BES Label Generator

### Create and edit labels

Click **Add label**, select its row, and enter text in the controls below the table.
Set **Copies** for each label. Change the maximum point size, weight, and alignment
on each line, or leave them on **Default** to use the template. The app shrinks text
as needed to fit. Use **Duplicate** or **Delete** on the selected row.

### Choose a template and line count

Go to **Template → Edit template → Text lines** to choose **1–{MAX_LINES} lines**.
The project uses one template for all labels. Set its dimensions, lower blank wrapping
area, padding, font, cutting guides, and default copies in the same dialog. The
remaining height above the blank area is printable. Use **Save template as** and
**Load template** to reuse settings across projects.

The default BES network cable template is **25 × 30 mm**, with a **15 mm printed
area**, a **15 mm blank wrapping area**, **three bold centered lines**, and
**two copies** per cable.

### Import and save

- **File → Import CSV** maps your headers to text lines and an optional quantity.
  You can map CSV to any supported line count. Unmapped lines stay blank.
  A blank or unmapped quantity uses the template default.
- **File → Import BES inventory** opens `inventory/cables.csv`. Check the sections
  you want to import (or Select all). Planned cables import as pairs; unassigned endpoints are skipped.
- Check the **Print** column on the label rows you want to include in the sheet.
  Use **Check all** or **Uncheck all** to change the entire print selection.
- To reuse an intact partially printed sheet, use **Sheet → Paper, margins and
  spacing** and enter the number of used first-sheet positions. Reset it to zero
  for a new sheet.
- **File → Save project** keeps labels, formatting, quantities, template, and sheet
  settings in JSON. **Export CSV** exports the text and quantities.

### Preview and print

Use **Sheet → Paper, margins and spacing** to choose US Letter, A4, or custom paper.
The app arranges the copies and adds pages as needed. Use **Label preview** to
inspect the selected label and **Sheet preview** to check the layout and browse pages.

Choose **File → Export PDF** or **Print via PDF viewer**. In the viewer, match the
paper size and select **Actual size / 100%**. Measure a test print before cutting.
""")
        layout.addWidget(guide)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class CategoryDialog(QDialog):
    def __init__(self, parent, counts):
        super().__init__(parent)
        self.setWindowTitle("Select cable categories")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Choose the cable categories to import."))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        items = QVBoxLayout(content)
        self.checks = {}
        for category, count in counts.items():
            check = QCheckBox(f"{category} ({count} cables)")
            check.setEnabled(count > 0)
            check.toggled.connect(self.update_buttons)
            items.addWidget(check)
            self.checks[category] = check
        items.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll)
        controls = QHBoxLayout()
        for title, value in (("Select all", True), ("Clear all", False)):
            button = QPushButton(title)
            button.clicked.connect(lambda checked=False, value=value: self.set_all(value))
            controls.addWidget(button)
        layout.addLayout(controls)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                        QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Import")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.update_buttons()
        self.resize(430, 400)

    def set_all(self, checked):
        for check in self.checks.values():
            if check.isEnabled():
                check.setChecked(checked)

    def update_buttons(self):
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
            any(check.isChecked() for check in self.checks.values()))

    def accept(self):
        self.result_value = [category for category, check in self.checks.items()
                             if check.isChecked()]
        if self.result_value:
            super().accept()


class InventoryDialog(QDialog):
    def __init__(self, parent, data, ready, skipped):
        super().__init__(parent)
        self.setWindowTitle("BES cable inventory")
        self.resize(1100, 650)
        layout = QVBoxLayout(self)
        summary = QLabel(
            f"{ready + skipped} cable records · {ready} printable · "
            f"{skipped} withheld · Label approval: {data['label_approval']}"
        )
        layout.addWidget(summary)
        tree = QTreeWidget()
        tree.setHeaderLabels(["Cable type / endpoint A", "Endpoint B", "Purpose", "Status", "Notes"])
        for category, records in data["cables"].items():
            group = QTreeWidgetItem(tree, [f"{category.replace('_', ' ').title()} ({len(records)})"])
            for record in records:
                notes = str(record.get("notes", ""))
                child = QTreeWidgetItem(group, [
                    endpoint_text(record["a"]), endpoint_text(record["b"]),
                    record["purpose"], record["status"].replace("_", " "), notes,
                ])
                child.setToolTip(4, notes)
            group.setExpanded(True)
        tasks = data.get("verification_tasks", [])
        if isinstance(tasks, list) and tasks:
            group = QTreeWidgetItem(tree, [f"Verification tasks ({len(tasks)})"])
            for task in tasks:
                if isinstance(task, dict):
                    action = str(task.get("action", ""))
                    item = QTreeWidgetItem(group, [str(task.get("topic", "")), "", "", "To verify", action])
                    item.setToolTip(4, action)
        for column, width in enumerate((260, 230, 220, 140, 350)):
            tree.setColumnWidth(column, width)
        layout.addWidget(tree)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        if ready:
            button = buttons.addButton(f"Import {ready} approved cables",
                                       QDialogButtonBox.ButtonRole.AcceptRole)
            button.clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


def combo(items):
    control = QComboBox()
    control.addItems(items)
    return control


def spin(value, low=0, high=2000, decimals=2):
    control = QDoubleSpinBox()
    control.setDecimals(decimals)
    control.setRange(low, high)
    control.setValue(value)
    return control


def integer(value, low, high):
    control = QSpinBox()
    control.setRange(low, high)
    control.setValue(value)
    return control


def checkbox(value):
    control = QCheckBox()
    control.setChecked(value)
    return control


class FormDialog(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        body = QWidget()
        self.form = QFormLayout(body)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(body)
        layout.addWidget(scroll)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(440, 475)

    def add(self, label, control):
        self.form.addRow(label, control)
        return control


class TemplateDialog(FormDialog):
    def __init__(self, parent, template):
        super().__init__(parent, "Label template")
        self.name = self.add("Name", QLineEdit(template.name))
        self.width = self.add("Width (mm)", spin(template.width, 1))
        self.height = self.add("Height (mm)", spin(template.height, 1))
        self.wrap = self.add("Lower blank area (mm)", spin(template.wrap))
        self.printed = self.add("Upper printed area (mm)", QLineEdit())
        self.printed.setReadOnly(True)
        for control in (self.height, self.wrap):
            control.valueChanged.connect(self.update_printed)
        self.update_printed()
        self.padding = self.add("Internal padding (mm)", spin(template.padding))
        self.lines = self.add("Text lines", integer(template.lines, 1, MAX_LINES))
        self.family = self.add("Font family", combo(FAMILIES))
        self.family.setCurrentText(template.family)
        self.size = self.add("Maximum font size (pt)", spin(template.size, 0.1, 300))
        self.bold = self.add("Bold", checkbox(template.bold))
        self.align = self.add("Alignment", combo(ALIGNMENTS))
        self.align.setCurrentText(template.align)
        self.guides = self.add("Cutting guides", checkbox(template.guides))
        self.copies = self.add("Default copies", integer(template.copies, 1, MAX_COPIES))
        self.compact_detail = self.add("Compact optional third detail", checkbox(template.compact_detail))

    def update_printed(self):
        self.printed.setText(f"{self.height.value() - self.wrap.value():.2f}")

    def accept(self):
        self.result_value = Template(
            self.name.text(), self.width.value(), self.height.value(), self.wrap.value(),
            self.padding.value(), self.lines.value(), self.family.currentText(), self.size.value(),
            self.bold.isChecked(), self.align.currentText(), self.guides.isChecked(),
            self.copies.value(), self.compact_detail.isChecked(),
        )
        try:
            validate_template(self.result_value)
        except ValueError as exc:
            QMessageBox.warning(self, "Template", str(exc))
            return
        super().accept()


class SheetDialog(FormDialog):
    def __init__(self, parent, sheet):
        super().__init__(parent, "Sheet settings")
        self.paper = self.add("Paper", combo([*PAPER, "Custom"]))
        size = (sheet.width, sheet.height)
        self.paper.setCurrentText(next((name for name, dimensions in PAPER.items()
                                        if dimensions == size), "Custom"))
        self.width = self.add("Width (mm)", spin(sheet.width, 1))
        self.height = self.add("Height (mm)", spin(sheet.height, 1))
        self.left = self.add("Left margin (mm)", spin(sheet.left))
        self.right = self.add("Right margin (mm)", spin(sheet.right))
        self.top = self.add("Top margin (mm)", spin(sheet.top))
        self.bottom = self.add("Bottom margin (mm)", spin(sheet.bottom))
        self.gap_x = self.add("Horizontal gap (mm)", spin(sheet.gap_x))
        self.gap_y = self.add("Vertical gap (mm)", spin(sheet.gap_y))
        self.skip_cells = self.add("Used first-sheet label positions", integer(sheet.skip_cells, 0, 1000000))
        self.paper.currentTextChanged.connect(self.update_dimensions)
        self.update_dimensions(self.paper.currentText())

    def update_dimensions(self, paper):
        custom = paper == "Custom"
        self.width.setEnabled(custom)
        self.height.setEnabled(custom)
        if paper in PAPER:
            width, height = PAPER[paper]
            self.width.setValue(width)
            self.height.setValue(height)

    def accept(self):
        self.result_value = Sheet(*(control.value() for control in
                                   (self.width, self.height, self.left, self.right, self.top,
                                    self.bottom, self.gap_x, self.gap_y, self.skip_cells)))
        try:
            validate_sheet(self.result_value)
        except ValueError as exc:
            QMessageBox.warning(self, "Sheet settings", str(exc))
            return
        super().accept()


class CsvDialog(FormDialog):
    def __init__(self, parent, columns, line_count):
        super().__init__(parent, "Map CSV columns")
        self.lines = [self.mapping(f"Line {i + 1}", f"line_{i + 1}", columns)
                      for i in range(line_count)]
        self.quantity = self.mapping("Quantity (optional)", "quantity", columns)

    def mapping(self, label, default, columns):
        control = self.add(label, QComboBox())
        control.addItem("(Unmapped)", None)
        for column in columns:
            control.addItem(column, column)
        if default in columns:
            control.setCurrentIndex(control.findData(default))
        return control

    def accept(self):
        self.result_value = ([line.currentData() for line in self.lines],
                             self.quantity.currentData())
        if not any(self.result_value[0]):
            QMessageBox.warning(self, "CSV import", "Map at least one text line.")
            return
        super().accept()
