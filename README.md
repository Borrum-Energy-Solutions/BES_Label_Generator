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

In **File → Import BES inventory**, select `inventory/cables.yaml` from your local
`office-infrastructure` checkout. The review dialog groups every physical cable
record by category and shows endpoints, purpose, verification status and notes.
Incomplete candidates remain visible but cannot be added to the print project.

The YAML must use schema version 1 and a `cables` mapping of category names to
lists. Only when top-level `label_approval: approved` is set, a cable has
`status: field_verified`, both endpoints are complete, and its `label_lines`
contains exactly three approved nonblank strings will it import as a label
with **two identical copies**. Reversed duplicate endpoint pairs are skipped.
The checkout stays read-only. Approve wiring and the naming convention in the
infrastructure inventory before providing `label_lines`; no draft labels are
auto-generated. CSV and manually created labels are unchanged.

The older `network/port-map.md` is historical documentation, not the GUI import
source.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
