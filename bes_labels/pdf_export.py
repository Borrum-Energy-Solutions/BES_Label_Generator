from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from reportlab.pdfgen.canvas import Canvas

from .layout import PT, SheetLayout
from .render import draw_labels


def _canvas(target, width, height):
    canvas = Canvas(target, pagesize=(width * PT, height * PT), pageCompression=1)
    canvas.setTitle("BES Labels")
    canvas.setViewerPreference("PrintScaling", "None")
    return canvas


def label_pdf(template, label):
    stream = BytesIO()
    canvas = _canvas(stream, template.width, template.height)
    draw_labels(canvas, template, template.height, [(label, 0, 0)], {})
    canvas.showPage()
    canvas.save()
    return stream.getvalue()


def sheet_pdf(target, layout, pages):
    sheet = layout.sheet
    canvas = _canvas(target, sheet.width, sheet.height)
    fitted = {}
    for page in pages:
        draw_labels(canvas, layout.template, sheet.height, layout.placements(page), fitted)
        canvas.showPage()
    canvas.save()


def export_pdf(path, project):
    layout = SheetLayout(project)
    if not layout.page_count:
        raise ValueError("Select at least one label for printing before exporting.")
    path = Path(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        sheet_pdf(str(temporary), layout, range(layout.page_count))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
