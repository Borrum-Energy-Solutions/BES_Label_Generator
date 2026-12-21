from copy import deepcopy
import csv
from io import BytesIO
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QScrollArea, QSplitter, QTabWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from . import __version__
from .bes_inventory import labels_from_inventory, read_cable_inventory
from .csv_data import csv_columns, export_csv, import_csv
from .dialogs import (CategoryDialog, CsvDialog, HelpDialog, InventoryDialog, SheetDialog,
                      TemplateDialog, combo, integer, spin)
from .layout import SheetLayout
from .models import ALIGNMENTS, MAX_COPIES, Label, Line, Project, Sheet
from .patch_csv import (read_patch, categories, selected_rows, patch_template,
                        paired_sheet, labels_from_patch)
from .pdf_export import export_pdf, label_pdf, sheet_pdf
from .preview import Preview
from .storage import load_project, load_template, save_project, save_template


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.project = Project()
        self.path = None
        self.selected = -1
        self.dirty = False
        self.editors = []
        self.preview_timer = QTimer(self, interval=120, singleShot=True)
        self.preview_timer.timeout.connect(self.refresh_previews)
        self.resize(1120, 720)
        self._build_ui()
        self.refresh_table()

    def _build_ui(self):
        file = self.menuBar().addMenu("&File")
        template = self.menuBar().addMenu("&Template")
        sheet = self.menuBar().addMenu("&Sheet")
        help_menu = self.menuBar().addMenu("&Help")
        toolbar = self.addToolBar("Project")
        toolbar.setMovable(False)

        def action(menu, title, callback, shortcut=None, show=False):
            item = menu.addAction(title)
            item.triggered.connect(callback)
            if shortcut:
                item.setShortcut(shortcut)
            if show:
                toolbar.addAction(item)

        action(file, "New project", self.new_project, QKeySequence.StandardKey.New)
        action(file, "Open project…", self.open_project, QKeySequence.StandardKey.Open, True)
        action(file, "Save project", self.save, QKeySequence.StandardKey.Save, True)
        action(file, "Save project as…", lambda: self.save(as_new=True),
               QKeySequence.StandardKey.SaveAs)
        file.addSeparator()
        action(file, "Import CSV…", self.open_csv, show=True)
        action(file, "Import BES inventory…", self.open_inventory)
        action(file, "Export CSV…", self.write_csv)
        action(file, "Export PDF…", self.write_pdf, show=True)
        action(file, "Print via PDF viewer…", lambda: self.write_pdf(open_viewer=True))
        action(template, "Edit template…", self.edit_template, show=True)
        action(template, "Load template…", self.open_template)
        action(template, "Save template as…", self.write_template)
        action(sheet, "Paper, margins and spacing…", self.edit_sheet, show=True)
        action(help_menu, "How to use…", self.show_help, QKeySequence.StandardKey.HelpContents)

        split = QSplitter(Qt.Orientation.Horizontal)
        self.setCentralWidget(split)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        self.summary = QLabel()
        left_layout.addWidget(self.summary)
        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.currentCellChanged.connect(self.select_label)
        self.table.itemChanged.connect(self.update_print_selection)
        left_layout.addWidget(self.table, 1)
        buttons = QHBoxLayout()
        self.add_button = self.button(buttons, "Add label", self.add_label)
        self.duplicate_button = self.button(buttons, "Duplicate", self.duplicate_label)
        self.delete_button = self.button(buttons, "Delete", self.delete_label)
        self.button(buttons, "Check all", lambda: self.set_print_selection(True))
        self.button(buttons, "Uncheck all", lambda: self.set_print_selection(False))
        left_layout.addLayout(buttons)

        self.editor_area = QScrollArea()
        self.editor_area.setWidgetResizable(True)
        self.editor_area.setMinimumHeight(175)
        left_layout.addWidget(self.editor_area, 1)
        split.addWidget(left)

        tabs = QTabWidget()
        self.label_preview = Preview()
        tabs.addTab(self.label_preview, "Label preview")
        pages = QWidget()
        pages_layout = QVBoxLayout(pages)
        self.sheet_preview = Preview()
        pages_layout.addWidget(self.sheet_preview, 1)
        controls = QHBoxLayout()
        self.page = integer(1, 1, 1)
        self.page.valueChanged.connect(self.queue_preview)
        controls.addWidget(QLabel("Page"))
        controls.addWidget(self.page)
        self.page_count = QLabel()
        controls.addWidget(self.page_count)
        controls.addStretch()
        pages_layout.addLayout(controls)
        tabs.addTab(pages, "Sheet preview")
        split.addWidget(tabs)
        split.setSizes([620, 500])

    @staticmethod
    def button(layout, text, callback):
        button = QPushButton(text)
        button.clicked.connect(callback)
        layout.addWidget(button)
        return button

    def show_help(self):
        dialog = HelpDialog(self)
        dialog.exec()
        dialog.deleteLater()

    def refresh_table(self, row=0):
        template = self.project.template
        self.update_summary()
        self.table.blockSignals(True)
        self.table.clear()
        headers = ["Print", *(f"Line {i + 1}" for i in range(template.lines)), "Copies"]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setRowCount(len(self.project.labels))
        for index in range(len(self.project.labels)):
            self.update_table_row(index)
        row = min(row, len(self.project.labels) - 1)
        if row >= 0:
            self.table.setCurrentCell(row, 0)
        self.table.blockSignals(False)
        self.select_label(row, force=True)
        self.update_title()

    def update_summary(self):
        template = self.project.template
        selected = [label for label in self.project.labels if label.print_enabled]
        copies = sum(label.quantity for label in selected)
        self.summary.setText(
            f"{template.name}  ·  {template.width:g} × {template.height:g} mm"
            f"  ·  {len(selected)}/{len(self.project.labels)} rows checked  ·  {copies} labels")

    def update_table_row(self, row):
        label = self.project.labels[row]
        blocked = self.table.blockSignals(True)
        check = QTableWidgetItem()
        check.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable |
                       Qt.ItemFlag.ItemIsUserCheckable)
        check.setCheckState(Qt.CheckState.Checked if label.print_enabled else Qt.CheckState.Unchecked)
        check.setToolTip("Include this row in the sheet and print PDF")
        self.table.setItem(row, 0, check)
        values = [*(line.text for line in label.lines), str(label.quantity)]
        for column, value in enumerate(values, start=1):
            self.table.setItem(row, column, QTableWidgetItem(value))
        self.table.blockSignals(blocked)

    def update_print_selection(self, item):
        if item.column() != 0 or not 0 <= item.row() < len(self.project.labels):
            return
        enabled = item.checkState() == Qt.CheckState.Checked
        label = self.project.labels[item.row()]
        if label.print_enabled != enabled:
            label.print_enabled = enabled
            self.changed()

    def set_print_selection(self, enabled):
        blocked = self.table.blockSignals(True)
        modified = False
        for row, label in enumerate(self.project.labels):
            if label.print_enabled != enabled:
                label.print_enabled = enabled
                self.table.item(row, 0).setCheckState(
                    Qt.CheckState.Checked if enabled else Qt.CheckState.Unchecked)
                modified = True
        self.table.blockSignals(blocked)
        if modified:
            self.changed()

    def select_label(self, row, column=0, previous_row=-1, previous_column=0, force=False):
        if row == self.selected and not force:
            return
        self.selected = row
        selected = 0 <= row < len(self.project.labels)
        self.duplicate_button.setEnabled(selected)
        self.delete_button.setEnabled(selected)
        panel = QWidget()
        form = QFormLayout(panel)
        self.editors = []
        if selected:
            label = self.project.labels[row]
            self.quantity = integer(label.quantity, 1, MAX_COPIES)
            form.addRow("Copies", self.quantity)
            self.quantity.valueChanged.connect(self.update_label)
            grid = QGridLayout()
            for column, heading in enumerate(("Line text", "Max pt", "Weight", "Alignment")):
                grid.addWidget(QLabel(heading), 0, column)
            for index, line in enumerate(label.lines, 1):
                content = QLineEdit(line.text)
                content.setPlaceholderText(f"Line {index}")
                content.setAccessibleName(f"Line {index} text")
                size = spin(line.size or 0, 0, 300)
                size.setSpecialValueText("Default")
                size.setAccessibleName(f"Line {index} maximum point size")
                weight = combo(("Default", "Regular", "Bold"))
                weight.setCurrentIndex(0 if line.bold is None else 1 + line.bold)
                weight.setAccessibleName(f"Line {index} weight")
                align = combo(("Default", *ALIGNMENTS))
                align.setCurrentText(line.align or "Default")
                align.setAccessibleName(f"Line {index} alignment")
                for column, control in enumerate((content, size, weight, align)):
                    grid.addWidget(control, index, column)
                self.editors.append((content, size, weight, align))
                content.textChanged.connect(self.update_label)
                size.valueChanged.connect(self.update_label)
                weight.currentIndexChanged.connect(self.update_label)
                align.currentIndexChanged.connect(self.update_label)
            grid.setColumnStretch(0, 1)
            form.addRow(grid)
        else:
            form.addRow(QLabel("Add or import labels to begin."))
        self.editor_area.setWidget(panel)
        self.queue_preview()

    def update_label(self):
        label = self.project.labels[self.selected]
        label.quantity = self.quantity.value()
        label.lines = [
            Line(content.text(), size.value() or None, (None, False, True)[weight.currentIndex()],
                 align.currentText() if align.currentIndex() else None)
            for content, size, weight, align in self.editors
        ]
        self.update_table_row(self.selected)
        self.changed()

    def changed(self):
        self.dirty = True
        self.update_summary()
        self.update_title()
        self.queue_preview()

    def update_title(self):
        name = self.path.name if self.path else "Untitled"
        mark = "*" if self.dirty else ""
        self.setWindowTitle(f"{name}{mark} — BES Label Generator {__version__}")

    def queue_preview(self):
        self.preview_timer.start()

    def refresh_previews(self):
        try:
            if self.selected >= 0:
                label = self.project.labels[self.selected]
                self.label_preview.display(label_pdf(self.project.template, label))
            else:
                self.label_preview.display(message="Select a label.")
        except ValueError as exc:
            self.label_preview.display(message=str(exc))
        self.page_count.clear()
        self.page.setEnabled(False)
        try:
            layout = SheetLayout(self.project)
            self.page.blockSignals(True)
            self.page.setMaximum(max(1, layout.page_count))
            self.page.blockSignals(False)
            self.page.setEnabled(layout.page_count > 1)
            self.page_count.setText(f"of {layout.page_count}  ·  {layout.capacity} labels per sheet")
            if layout.page_count:
                stream = BytesIO()
                sheet_pdf(stream, layout, [self.page.value() - 1])
                self.sheet_preview.display(stream.getvalue())
            else:
                self.sheet_preview.display(message="Check at least one label row to preview the sheet.")
        except ValueError as exc:
            self.sheet_preview.display(message=str(exc))

    def append_labels(self, labels):
        if labels:
            start = len(self.project.labels)
            self.project.labels.extend(labels)
            self.changed()
            self.refresh_table(start)

    def add_label(self):
        self.append_labels([Label.from_text(self.project.template)])
        self.editors[0][0].setFocus()

    def duplicate_label(self):
        self.append_labels([deepcopy(self.project.labels[self.selected])])

    def delete_label(self):
        row = self.selected
        del self.project.labels[row]
        self.changed()
        self.refresh_table(row)

    def _attempt(self, callback, *args):
        try:
            return callback(*args)
        except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
            QMessageBox.warning(self, "BES Label Generator", str(exc))
            return None

    def choose(self, title, filters, saving=False):
        directory = str(self.path.parent) if self.path else ""
        if not saving:
            name, _ = QFileDialog.getOpenFileName(self, title, directory, filters)
            return Path(name) if name else None
        dialog = QFileDialog(self, title, directory, filters)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix(filters.partition("*.")[2].partition(")")[0])
        if dialog.exec():
            return Path(dialog.selectedFiles()[0])
        return None

    def can_leave(self):
        if not self.dirty:
            return True
        buttons = QMessageBox.StandardButton
        choice = QMessageBox.question(self, "Unsaved changes", "Save changes to this project?",
                                      buttons.Save | buttons.Discard | buttons.Cancel,
                                      buttons.Save)
        return choice == buttons.Discard or (choice == buttons.Save and self.save())

    def closeEvent(self, event):
        event.accept() if self.can_leave() else event.ignore()

    def set_project(self, project, path=None):
        self.project = project
        self.path = path
        self.dirty = False
        self.page.setValue(1)
        self.refresh_table()

    def new_project(self):
        if self.can_leave():
            self.set_project(Project())

    def open_project(self):
        path = self.choose("Open project", "Project (*.json)")
        if path and self.can_leave():
            project = self._attempt(load_project, path)
            if project is not None:
                self.set_project(project, path)

    def save(self, as_new=False):
        path = (self.choose("Save project", "Project (*.json)", saving=True)
                if as_new or not self.path else self.path)
        if path and self._attempt(self._save_project, path):
            self.path = path
            self.dirty = False
            self.update_title()
            return True
        return False

    def _save_project(self, path):
        save_project(path, self.project)
        return True

    def apply_template(self, template):
        count = template.lines
        for label in self.project.labels:
            if any(line != Line() for line in label.lines[count:]):
                QMessageBox.warning(self, "Label template",
                                    "Clear text and overrides on removed lines before reducing the line count.")
                return
        for label in self.project.labels:
            label.lines = label.lines[:count] + [Line() for _ in range(count - len(label.lines))]
        self.project.template = template
        self.changed()
        self.refresh_table(self.selected if self.selected >= 0 else 0)

    def edit_template(self):
        dialog = TemplateDialog(self, self.project.template)
        if dialog.exec():
            self.apply_template(dialog.result_value)

    def open_template(self):
        path = self.choose("Load template", "Template (*.json)")
        if path:
            template = self._attempt(load_template, path)
            if template is not None:
                self.apply_template(template)

    def write_template(self):
        path = self.choose("Save template", "Template (*.json)", saving=True)
        if path:
            self._attempt(save_template, path, self.project.template)

    def edit_sheet(self):
        dialog = SheetDialog(self, self.project.sheet)
        if dialog.exec():
            self.project.sheet = dialog.result_value
            self.changed()

    def open_csv(self):
        path = self.choose("Import CSV", "CSV (*.csv)")
        if not path:
            return
        columns = self._attempt(csv_columns, path)
        if columns:
            dialog = CsvDialog(self, columns, self.project.template.lines)
            if dialog.exec():
                labels = self._attempt(import_csv, path, self.project.template, *dialog.result_value)
                if labels is not None:
                    self.append_labels(labels)
                    self.statusBar().showMessage(f"Imported {len(labels)} CSV labels.", 8000)

    def open_inventory(self):
        default_inventory = (Path.home() / "Documents" / "Office_Infrastructure"
                             / "office-infrastructure" / "inventory" / "cables.csv")
        start = default_inventory if default_inventory.is_file() else Path.home() / "Documents"
        path, _ = QFileDialog.getOpenFileName(
            self, "Select the BES cable inventory", str(start), "Cable patch CSV (*.csv);;Legacy YAML (*.yaml *.yml)"
        )
        if not path:
            return
        if Path(path).suffix.lower() == ".csv":
            self.open_patch(path)
            return
        data = self._attempt(read_cable_inventory, path)
        if data is None:
            return
        result = self._attempt(labels_from_inventory, data, self.project.template)
        if result is None:
            return
        labels, skipped = result
        dialog = InventoryDialog(self, data, len(labels), skipped)
        if dialog.exec():
            self.append_labels(labels)
            self.statusBar().showMessage(f"Imported {len(labels)} approved cables.", 8000)

    def open_patch(self, path):
        rows = self._attempt(read_patch, path)
        if rows is None:
            return
        dialog = CategoryDialog(self, {category: len(selected_rows(rows, category))
                                      for category in categories(rows)})
        if not dialog.exec():
            return
        category = dialog.result_value
        selected = selected_rows(rows, category)
        if not selected:
            QMessageBox.information(self, "Cable patch", "No assigned cables in this section.")
            return
        if not self.project.labels:
            self.project.template = patch_template(self.project.template, selected)
            if self.project.sheet == Sheet():
                self.project.sheet = paired_sheet()
        elif self.project.template.lines == 3 and any(row["detail"] for row in selected):
            # Preserve existing three-line labels' purpose as line four.
            for label in self.project.labels:
                label.lines.insert(2, Line())
            self.project.template.lines = 4
            self.project.template.compact_detail = True
        labels = self._attempt(labels_from_patch, rows, self.project.template, category)
        if labels is not None:
            self.append_labels(labels)
            self.statusBar().showMessage(f"Imported {len(labels)} planned cable pairs.", 8000)

    def write_csv(self):
        path = self.choose("Export CSV", "CSV (*.csv)", saving=True)
        if path:
            self._attempt(export_csv, path, self.project)

    def write_pdf(self, open_viewer=False):
        path = self.choose("Export print-ready PDF", "PDF (*.pdf)", saving=True)
        if path:
            self._attempt(self._write_pdf, path, open_viewer)

    def _write_pdf(self, path, open_viewer):
        export_pdf(path, self.project)
        self.statusBar().showMessage("PDF exported. Print at Actual size / 100%.", 12000)
        if open_viewer:
            QMessageBox.information(self, "Print labels",
                                    "Select Actual size or 100% in your PDF viewer and match the paper size.")
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                QMessageBox.warning(self, "Open PDF", f"Open the exported file manually: {path}")
