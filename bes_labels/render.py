from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path
from struct import unpack

import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from .layout import PT
from .validation import validate_label

FONT_FILES = {
    "Barlow Condensed": ("BarlowCondensed_400Regular.ttf", "BarlowCondensed_700Bold.ttf"),
    "Vera Sans": ("Vera.ttf", "VeraBd.ttf"),
    "Arial": ("arial.ttf", "arialbd.ttf"),
    "Calibri": ("calibri.ttf", "calibrib.ttf"),
    "Courier New": ("cour.ttf", "courbd.ttf"),
    "Times New Roman": ("times.ttf", "timesbd.ttf"),
}


@lru_cache
def font_for(family, bold):
    directory = (Path(__file__).parent / "fonts" if family == "Barlow Condensed"
                 else Path(reportlab.__file__).parent / "fonts" if family == "Vera Sans"
                 else Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts")
    path = directory / FONT_FILES[family][bold]
    if not path.is_file():
        raise ValueError(f"Font unavailable: {family}. Select another font in Template.")
    name = family + (" Bold" if bold else " Regular")
    font = TTFont(name, str(path))
    pdfmetrics.registerFont(font)
    return font


@lru_cache(maxsize=4096)
def glyph_bounds(face, glyph):
    # The TrueType glyf header stores the outline bounds, including composites.
    position, end = face.glyphPos[glyph:glyph + 2]
    if position == end:
        return None
    offset = face.get_table_pos("glyf")[0] + position
    return tuple(value / face.unitsPerEm for value in
                 unpack(">4h", face.get_chunk(offset + 2, 8)))


def text_bounds(font, value, family):
    face = font.face
    left = right = advance = 0
    bottom = top = 0
    for char in value:
        code = ord(char)
        glyph = face.charToGlyph.get(code)
        if not glyph:
            raise ValueError(f"{family} has no glyph for {char!r}. Select another font.")
        bounds = glyph_bounds(face, glyph)
        if bounds:
            x_min, y_min, x_max, y_max = bounds
            left = min(left, advance + x_min)
            right = max(right, advance + x_max)
            bottom = min(bottom, y_min)
            top = max(top, y_max)
        advance += face.charWidths.get(code, face.defaultWidth) / 1000
    return left, bottom, max(right, advance), top


@dataclass(frozen=True)
class TextRun:
    text: str
    font: str
    size: float
    x: float
    baseline: float
    bounds: tuple[float, float, float, float]
    scale_x: float = 1.0


def fit_text(label, template):
    """Fit each line within its own slot, using embedded font bounds in points."""
    validate_label(label, template)
    padding = template.padding * PT
    available = (template.width - 2 * template.padding) * PT
    lines = label.lines
    if template.compact_detail and len(lines) == 4 and not lines[2].text.strip():
        lines = [lines[0], lines[1], lines[3]]
    slot = (template.printed_height - 2 * template.padding) * PT / len(lines)
    runs = []
    for index, line in enumerate(lines):
        if not line.text.strip():
            continue
        bold = template.bold if line.bold is None else line.bold
        font = font_for(template.family, bold)
        left, y_min, right, y_max = text_bounds(font, line.text, template.family)
        width = right - left
        height = y_max - y_min
        # Leave space for floating-point rounding in the PDF content stream.
        if template.family == "Barlow Condensed":
            cap = 11 if template.compact_detail and len(lines) == 4 else template.size
            size = min(line.size or template.size, cap, slot / max(height, 1e-9) * 0.999)
            scale_x = min(0.896, available / max(width * size, 1e-9) * 0.999)
        else:
            size = min(line.size or template.size, available / max(width, 1e-9) * 0.999,
                       slot / max(height, 1e-9) * 0.999)
            scale_x = 1.0
        align = line.align or template.align
        free_width = available - width * size * scale_x
        offset = {"Left": 0, "Center": free_width / 2, "Right": free_width}[align]
        baseline = padding + (index + 0.5) * slot + (y_min + y_max) * size / 2
        runs.append(TextRun(line.text, font.fontName, size, padding + offset - left * size * scale_x,
                            baseline, (padding + offset, baseline - y_max * size,
                                       padding + offset + width * size * scale_x, baseline - y_min * size), scale_x))
    return runs


def draw_labels(canvas, template, page_height, placements, fitted):
    guides = set()
    for label, x, y in placements:
        origin_x, origin_y = x * PT, (page_height - y) * PT
        key = id(label)
        if key not in fitted:
            fitted[key] = fit_text(label, template)
        for run in fitted[key]:
            canvas.setFont(run.font, run.size)
            canvas.saveState()
            canvas.translate(origin_x + run.x, origin_y - run.baseline)
            canvas.scale(run.scale_x, 1)
            canvas.drawString(0, 0, run.text)
            canvas.restoreState()
        if template.guides:
            left, top = round(origin_x, 8), round(origin_y, 8)
            right = round((x + template.width) * PT, 8)
            bottom = round((page_height - y - template.height) * PT, 8)
            guides.update(((left, top, right, top), (left, bottom, right, bottom),
                           (left, bottom, left, top), (right, bottom, right, top)))
    if guides:
        canvas.setStrokeGray(0.5)
        canvas.setLineWidth(0.25)
        canvas.lines(sorted(guides))
