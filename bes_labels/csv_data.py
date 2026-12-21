import csv

from .models import Label
from .validation import validate_label


def _reader(stream):
    reader = csv.DictReader(stream, strict=True)
    names = reader.fieldnames
    if not names or any(not name.strip() for name in names) or len(set(names)) != len(names):
        raise ValueError("CSV requires a header with unique, nonempty column names.")
    return reader


def csv_columns(path):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        return _reader(stream).fieldnames


def import_csv(path, template, columns, quantity_column=None):
    if len(columns) != template.lines or not any(columns):
        raise ValueError("Map at least one text line.")
    labels = []
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = _reader(stream)
        for column in [*columns, quantity_column]:
            if column is not None and column not in reader.fieldnames:
                raise ValueError(f"CSV column no longer exists: {column}")
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("Column count does not match the header.")
                value = row[quantity_column].strip() if quantity_column else ""
                label = Label.from_text(template, [row[col] if col else "" for col in columns],
                                        int(value) if value else None)
                validate_label(label, template)
            except ValueError as exc:
                raise ValueError(f"CSV row ending at line {reader.line_num}: {exc}") from exc
            labels.append(label)
    return labels


def export_csv(path, project):
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([*(f"line_{i + 1}" for i in range(project.template.lines)), "quantity"])
        for label in project.labels:
            writer.writerow([*(line.text for line in label.lines), label.quantity])
