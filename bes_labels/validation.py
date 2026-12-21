from math import isfinite

from .models import ALIGNMENTS, FAMILIES, MAX_COPIES, MAX_LINES


def number(value, name, low, high, integer=False):
    types = (int,) if integer else (int, float)
    if type(value) not in types or not low <= value <= high or not isfinite(value):
        raise ValueError(f"{name} must be between {low} and {high}.")


def validate_template(template):
    if not isinstance(template.name, str) or not template.name.strip():
        raise ValueError("Enter a template name.")
    for value, name in ((template.width, "Label width"), (template.height, "Label height")):
        number(value, name, 1, 2000)
    number(template.wrap, "Wrapping height", 0, template.height)
    number(template.padding, "Padding", 0, 1000)
    if 2 * template.padding >= min(template.width, template.printed_height):
        raise ValueError("The printed area must have room inside the padding.")
    number(template.lines, "Line count", 1, MAX_LINES, integer=True)
    number(template.size, "Font size", 0.1, 300)
    number(template.copies, "Default quantity", 1, MAX_COPIES, integer=True)
    if template.family not in FAMILIES or template.align not in ALIGNMENTS:
        raise ValueError("Unknown font family or alignment.")
    if any(type(value) is not bool for value in (template.bold, template.guides, template.compact_detail)):
        raise ValueError("Template weight and guides must be boolean values.")


def validate_sheet(sheet):
    for name in ("width", "height"):
        number(getattr(sheet, name), f"Paper {name}", 1, 2000)
    for name in ("left", "right", "top", "bottom", "gap_x", "gap_y"):
        number(getattr(sheet, name), name, 0, 2000)
    number(sheet.skip_cells, "Used first-sheet positions", 0, 1000000, integer=True)
    if sheet.left + sheet.right >= sheet.width or sheet.top + sheet.bottom >= sheet.height:
        raise ValueError("Page margins must leave printable space.")


def validate_label(label, template):
    number(label.quantity, "Quantity", 1, MAX_COPIES, integer=True)
    if type(label.print_enabled) is not bool:
        raise ValueError("Print selection must be a boolean.")
    if len(label.lines) != template.lines:
        raise ValueError(f"Each label must have {template.lines} lines.")
    for line in label.lines:
        if not isinstance(line.text, str) or any(
            not char.isprintable() for char in line.text
        ):
            raise ValueError("Each line must contain printable text without line breaks.")
        if line.size is not None:
            number(line.size, "Line font size", 0.01, 300)
        if line.bold is not None and type(line.bold) is not bool:
            raise ValueError("Invalid line weight.")
        if line.align is not None and line.align not in ALIGNMENTS:
            raise ValueError("Invalid line alignment.")


def validate_project(project):
    validate_template(project.template)
    validate_sheet(project.sheet)
    for label in project.labels:
        validate_label(label, project.template)
