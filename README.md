# BES Label Generator 1.0.0

Windows desktop application for designing labels and printing them on plain paper through a PDF viewer.

## Install and run in PowerShell

From the checkout, use 64-bit CPython 3.14.7. If the launcher is unavailable, use the full path to the installed Python executable as shown in the comment below.

```powershell
py -3.14 -c "import sys, platform; print(sys.version, platform.machine()); assert sys.version_info[:3] == (3, 14, 7)"
py -3.14 -m venv .venv

# If py is unavailable, run the two Python commands above with this executable.
# & "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe" -m venv .venv

.\.venv\Scripts\python.exe -m pip install --dry-run --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -m bes_labels
```

Open the [sample project](examples/bes-cable-labels.json) with **File → Open project**, or launch it directly.

```powershell
.\.venv\Scripts\python.exe -m bes_labels .\examples\bes-cable-labels.json
```

## Design and print

1. Add a label or import rows from the File menu. Select a row and edit its lines, maximum font sizes, weight, alignment, and copy count below the table.
2. Use **Template → Edit template** for label dimensions and defaults. Each project uses one active template across its sheet grid. Save a template JSON file to reuse it in other projects. The lower blank height determines the height of the upper printed area. Each text line fits inside its own slot, and the font size is a maximum.
3. Set paper, margins, and spacing in the **Sheet** menu. Check the label and sheet preview tabs, then save the project as JSON.
4. Use **File → Print via PDF viewer** or export a PDF and open it. Match the paper size in the print dialog and select **Actual size** or **100%**. Measure a test print before cutting a batch.

The default template measures 25 × 30 mm with a 15 mm upper printed area and a 15 mm lower wrap. It uses three bold, centered lines and two copies. On US Letter with 10 mm margins and zero gaps it fits 7 columns × 8 rows, or 56 labels per sheet. Adjacent guides share one thin vector line. Vera Sans is bundled with ReportLab. The other listed fonts use installed Windows TrueType files. The app reports unsupported characters instead of silently substituting glyphs. Text is intended for scripts that can be rendered without bidirectional layout or complex shaping.

## CSV format

Use comma-separated UTF-8 with a header. UTF-8 with BOM is accepted. Quote fields containing commas or quotes using standard CSV rules. Each row represents one label design.

```csv
line_1,line_2,line_3,quantity
SAMPLE A,DEMO CABLE,END 01,2
SAMPLE B,DEMO CABLE,END 02,2
```

Map any source column to any line in the import dialog. An unmapped line is blank. An unmapped or blank quantity uses the template default. A mapped quantity must be an integer from 1 to 10,000. CSV export includes text and quantities. Save project JSON to retain per-line formatting, the template, and sheet settings.

## BES infrastructure import

The authoritative patch is `inventory/cables.csv` in the local
`office-infrastructure` checkout. Use **File → Import BES inventory**, select
that file, and check any combination of cable categories (or Select all). Importing is read-only.
Assigned planned and verified cables become two identical labels. A blank source
is allowed on a power label for handwriting; other unassigned rows are skipped.
An optional `detail` column becomes a fourth printed line before the purpose;
labels without detail remain three-line labels. The BES preset uses the bundled
Barlow Condensed font at 13 pt (11 pt for four lines, width fitted), 25 × 30 mm geometry and 15 mm
printed height by default. Custom templates can be used for thinner cables.

The first import into an empty default project uses a centered 6 × 8 paired grid
on US Letter, matching the thick-cable PDF. To reuse an intact partially printed
sheet, keep the same dimensions and margins and set **Sheet → Paper, margins and
spacing → Used first-sheet label positions** to the count of already used
individual cells, read left to right/top to bottom (e.g. 10 = five pairs).
The offset applies only on the first page. Reset to zero for fresh paper.
Preview before printing at Actual size / 100%. Do not feed damaged or cut-up
paper through the printer.

Use the **Print** checkbox at the beginning of each row to include or exclude it
from the sheet preview and PDF. **Check all** and **Uncheck all** make it easy
to select a small batch quickly. The project saves these checkboxes; unchecked rows
remain editable and are included in ordinary CSV export.

Select a section, then use **File → Export CSV** if you want a separate editable
label CSV; this does not edit the canonical cable patch. The normal CSV import
and manual editor remain available. Legacy YAML import remains read-only.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
