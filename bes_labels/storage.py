import json
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from .models import Label, Line, Project, Sheet, Template
from .validation import validate_project, validate_template


def _read(path):
    with open(path, encoding="utf-8-sig") as stream:
        content = json.load(stream)
    if not isinstance(content, dict) or type(content.get("version")) is not int or content["version"] != 1:
        raise ValueError("Unsupported JSON format version.")
    return content


def _write(path, content):
    path = Path(path)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                            delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(json.dumps({"version": 1, **content}, indent=2,
                                        ensure_ascii=False, allow_nan=False) + "\n",
                             encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def load_project(path):
    data = _read(path)
    project = Project(
        Template(**data["template"]),
        Sheet(**data["sheet"]),
        [Label([Line(**line) for line in label["lines"]], label["quantity"],
               label.get("print_enabled", True))
         for label in data["labels"]],
    )
    validate_project(project)
    return project


def save_project(path, project):
    validate_project(project)
    _write(path, asdict(project))


def load_template(path):
    template = Template(**_read(path)["template"])
    validate_template(template)
    return template


def save_template(path, template):
    validate_template(template)
    _write(path, {"template": asdict(template)})
