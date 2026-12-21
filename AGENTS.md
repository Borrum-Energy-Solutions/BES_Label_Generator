# Working on BES Label Generator

- Use a repository-local virtual environment and check dependency wheels against Windows CPython 3.14.7.
- Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` before committing.
- Keep geometry in millimetres until rendering. Use the same ReportLab rendering for preview and export.
- Treat the local infrastructure checkout as read-only. Import only explicitly recorded physical endpoints.
- Use core modules for reusable project, CSV, layout, and rendering behavior. Keep BES inventory parsing and PySide6 UI logic separate.
- Update documentation and examples when persisted formats or print defaults change.
