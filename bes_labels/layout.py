from bisect import bisect_right
from itertools import accumulate
from math import floor

from .validation import validate_sheet, validate_template

PT = 72 / 25.4


class SheetLayout:
    """Uniform grid with top-left origins, measured in millimetres."""

    def __init__(self, project):
        self.template = template = project.template
        self.sheet = sheet = project.sheet
        validate_template(template)
        validate_sheet(sheet)
        self.columns = self._fit(sheet.width - sheet.left - sheet.right,
                                 template.width, sheet.gap_x)
        self.rows = self._fit(sheet.height - sheet.top - sheet.bottom,
                              template.height, sheet.gap_y)
        self.capacity = self.columns * self.rows
        if not self.capacity:
            raise ValueError("No labels fit on the sheet with these margins.")
        if sheet.skip_cells >= self.capacity:
            raise ValueError("Used first-sheet positions must be smaller than sheet capacity.")
        self.labels = [label for label in project.labels if label.print_enabled]
        self.ends = list(accumulate(label.quantity for label in self.labels))
        self.total = self.ends[-1] if self.ends else 0
        self.page_count = ((self.total + sheet.skip_cells + self.capacity - 1) // self.capacity
                           if self.total else 0)

    @staticmethod
    def _fit(space, size, gap):
        return floor((space + gap + 1e-9) / (size + gap))

    def placements(self, page):
        if not 0 <= page < self.page_count:
            return
        start = max(0, page * self.capacity - self.sheet.skip_cells)
        stop = min((page + 1) * self.capacity - self.sheet.skip_cells, self.total)
        index = bisect_right(self.ends, start)
        for position in range(start, stop):
            if position == self.ends[index]:
                index += 1
            row, column = divmod(position + self.sheet.skip_cells - page * self.capacity, self.columns)
            x = self.sheet.left + column * (self.template.width + self.sheet.gap_x)
            y = self.sheet.top + row * (self.template.height + self.sheet.gap_y)
            yield self.labels[index], x, y
