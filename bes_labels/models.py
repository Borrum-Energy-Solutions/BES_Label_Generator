from dataclasses import dataclass, field

ALIGNMENTS = ("Left", "Center", "Right")
FAMILIES = ("Barlow Condensed", "Vera Sans", "Arial", "Calibri", "Courier New", "Times New Roman")
PAPER = {"US Letter": (215.9, 279.4), "A4": (210.0, 297.0)}
MAX_LINES = 32
MAX_COPIES = 10000


@dataclass
class Template:
    name: str = "BES network cable"
    width: float = 25
    height: float = 30
    wrap: float = 15
    padding: float = 1
    lines: int = 3
    family: str = "Vera Sans"
    size: float = 36
    bold: bool = True
    align: str = "Center"
    guides: bool = True
    copies: int = 2
    compact_detail: bool = False

    @property
    def printed_height(self):
        return self.height - self.wrap


@dataclass
class Line:
    text: str = ""
    size: float | None = None
    bold: bool | None = None
    align: str | None = None


@dataclass
class Label:
    lines: list[Line]
    quantity: int
    print_enabled: bool = True

    @classmethod
    def from_text(cls, template, texts=(), quantity=None):
        lines = [Line(text) for text in texts]
        lines.extend(Line() for _ in range(template.lines - len(lines)))
        return cls(lines, template.copies if quantity is None else quantity)


@dataclass
class Sheet:
    width: float = 215.9
    height: float = 279.4
    left: float = 10
    right: float = 10
    top: float = 10
    bottom: float = 10
    gap_x: float = 0
    gap_y: float = 0
    skip_cells: int = 0


@dataclass
class Project:
    template: Template = field(default_factory=Template)
    sheet: Sheet = field(default_factory=Sheet)
    labels: list[Label] = field(default_factory=list)
