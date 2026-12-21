"""Read the operator's canonical cable patch without changing it."""
import csv
from dataclasses import replace
from pathlib import Path

from .models import Label, Sheet, Template
from .validation import validate_label

COLUMNS = ("source", "destination", "detail", "purpose", "category", "status", "notes")


def read_patch(source):
    path = Path(source)
    if path.is_dir():
        path = path / "inventory" / "cables.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(COLUMNS).issubset(reader.fieldnames or ()):
            raise ValueError("Select inventory/cables.csv (missing patch columns).")
        rows = []
        for n, row in enumerate(reader, 2):
            if None in row or any(row[key] is None for key in COLUMNS):
                raise ValueError(f"Invalid patch CSV row {n}.")
            rows.append({key: row[key].strip() for key in COLUMNS})
    return rows


def categories(rows):
    return list(dict.fromkeys(row["category"] for row in rows if row["category"]))


def selected_rows(rows, category=None):
    chosen = None if category is None else {category} if isinstance(category, str) else set(category)
    return [r for r in rows if (chosen is None or r["category"] in chosen)
            and r["status"].upper() in {"PLANNED", "VERIFIED", "FIELD_VERIFIED"}
            and r["destination"] and r["purpose"]
            and (r["source"] or r["category"] == "POWER")]


def patch_template(template, rows):
    count = 4 if any(r["detail"] for r in rows) else 3
    return replace(template, name="BES patch", family="Barlow Condensed",
                   size=13, lines=count, compact_detail=True, copies=2)


def paired_sheet():
    # Same centered 6 x 8 grid as the approved 25 x 30 mm direct PDF.
    return Sheet(left=32.95, right=32.95, top=19.7, bottom=19.7)


def labels_from_patch(rows, template, category=None):
    labels = []
    for r in selected_rows(rows, category):
        if template.lines == 4:
            texts = [r["source"], r["destination"], r["detail"], r["purpose"]]
        elif template.lines == 3 and not r["detail"]:
            texts = [r["source"], r["destination"], r["purpose"]]
        else:
            raise ValueError("Use a four-line template for patch rows containing detail.")
        label = Label.from_text(template, texts, quantity=2)
        validate_label(label, template)
        labels.append(label)
    return labels
