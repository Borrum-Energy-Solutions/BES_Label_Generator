from pathlib import Path
import re

from .models import Label
from .validation import validate_label

ENDPOINTS = ("Switch", "Port", "Connected device", "Device NIC")


def _cells(line):
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip()[1:-1])]


def import_inventory(source, template):
    """Read observed endpoints from the checkout's physical port map."""
    if template.lines != 3:
        raise ValueError("Select a three-line template before importing BES cables.")
    path = Path(source)
    if path.is_dir():
        port_map = path / "network" / "port-map.md"
        nested_map = path / "office-infrastructure" / "network" / "port-map.md"
        path = port_map if port_map.is_file() or not nested_map.is_file() else nested_map
    if not path.is_file():
        raise ValueError(f"Could not find the port map at {path}. Select the port-map.md file.")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    for index, line in enumerate(lines):
        if line.strip().startswith("|") and set(ENDPOINTS).issubset(_cells(line)):
            header = _cells(line)
            break
    else:
        raise ValueError("The port map is missing its physical endpoint columns.")
    delimiter = lines[index + 1:index + 2]
    if not delimiter or not delimiter[0].strip().startswith("|"):
        raise ValueError("The port map is missing its table separator.")
    labels, seen = [], set()
    skipped = 0
    for line in lines[index + 2:]:
        if not line.strip().startswith("|"):
            break
        cells = _cells(line)
        if len(cells) != len(header):
            raise ValueError("A port-map row has the wrong number of columns.")
        switch, port, device, nic = (cells[header.index(name)].strip("`") for name in ENDPOINTS)
        endpoints = (switch, port, device, nic)
        if any(value.casefold() in {"", "unknown", "-", "—", "n/a", "tbd", "null"}
               for value in endpoints) or endpoints in seen:
            skipped += 1
            continue
        seen.add(endpoints)
        label = Label.from_text(template, [switch, f"{port} / {device}", nic])
        validate_label(label, template)
        labels.append(label)
    return labels, skipped
