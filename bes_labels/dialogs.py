from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QLineEdit, QMessageBox, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from .models import ALIGNMENTS, FAMILIES, MAX_COPIES, MAX_LINES, PAPER, Sheet, Template
from .validation import validate_sheet, validate_template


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

    def update_printed(self):
        self.printed.setText(f"{self.height.value() - self.wrap.value():.2f}")

    def accept(self):
        self.result_value = Template(
            self.name.text(), self.width.value(), self.height.value(), self.wrap.value(),
            self.padding.value(), self.lines.value(), self.family.currentText(), self.size.value(),
            self.bold.isChecked(), self.align.currentText(), self.guides.isChecked(),
            self.copies.value(),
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
                                    self.bottom, self.gap_x, self.gap_y)))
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
