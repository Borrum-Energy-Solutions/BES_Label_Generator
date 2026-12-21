from pathlib import Path
import re

import yaml

from .models import Label
from .validation import validate_label

ENDPOINTS = ("Switch", "Port", "Connected device", "Device NIC")


def _cells(line):
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip()[1:-1])]


def _source_path(source):
    path = Path(source)
    if not path.is_dir():
        return path
    for checkout in (path, path / "office-infrastructure"):
        candidate = checkout / "inventory" / "cables.yaml"
        if candidate.is_file():
            return candidate
    for checkout in (path, path / "office-infrastructure"):
        candidate = checkout / "network" / "port-map.md"
        if candidate.is_file():
            return candidate
    raise ValueError("No inventory/cables.yaml found in the checkout.")


def read_cable_inventory(source):
    """Read physical cable records, including pending candidates, without making labels."""
    path = _source_path(source)
    if path.suffix.lower() not in (".yaml", ".yml"):
        raise ValueError("Select inventory/cables.yaml, not the historical Markdown port map.")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid cable inventory YAML: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Unsupported cable inventory schema version.")
    if data.get("label_approval") not in {"pending", "approved"}:
        raise ValueError("Cable inventory must declare label_approval: pending or approved.")
    sections = data.get("cables")
    if not isinstance(sections, dict):
        raise ValueError("Expected cable categories under cables.")
    for category, records in sections.items():
        if not isinstance(category, str) or not isinstance(records, list):
            raise ValueError("Cable categories must contain lists of records.")
        for index, record in enumerate(records, 1):
            context = f"{category} record {index}"
            if not isinstance(record, dict):
                raise ValueError(f"{context}: expected a cable record.")
            for end in ("a", "b"):
                endpoint = record.get(end)
                if not isinstance(endpoint, dict) or not all(
                    key in endpoint for key in ("device", "termination_type", "termination")
                ):
                    raise ValueError(f"{context}: missing endpoint {end}.")
                if any(value is not None and not isinstance(value, str)
                       for value in (endpoint["device"], endpoint["termination_type"],
                                     endpoint["termination"])):
                    raise ValueError(f"{context}: invalid endpoint {end}.")
            if not isinstance(record.get("purpose"), str) or not isinstance(record.get("status"), str):
                raise ValueError(f"{context}: purpose and status must be text.")
    return data


def endpoint_text(endpoint):
    device = endpoint["device"] or "Unknown device"
    termination = endpoint["termination"] or "Unknown port"
    side = {"front_port": "front ", "rear_port": "rear "}.get(endpoint["termination_type"], "")
    return f"{device} {side}{termination}"


def _endpoint_key(endpoint):
    unknown = {"", "unknown", "-", "—", "n/a", "tbd", "null"}
    values = tuple(endpoint[key] for key in ("device", "termination_type", "termination"))
    if any(not isinstance(value, str) or value.strip().casefold() in unknown for value in values):
        return None
    return tuple(value.strip().casefold() for value in values)


def labels_from_inventory(data, template):
    """Only approved, field-verified, complete physical cable segments become labels."""
    total = sum(len(rows) for rows in data["cables"].values())
    if data["label_approval"] != "approved":
        return [], total
    if template.lines != 3:
        raise ValueError("Select a three-line template before importing BES cables.")
    labels, seen = [], set()
    for rows in data["cables"].values():
        for record in rows:
            if record["status"] != "field_verified":
                continue
            a, b = (_endpoint_key(record[end]) for end in ("a", "b"))
            if a is None or b is None or a == b:
                continue
            key = tuple(sorted((a, b)))
            if key in seen:
                continue
            # Approval includes the exact three printed lines; never guess a naming convention.
            lines = record.get("label_lines")
            if not isinstance(lines, list) or len(lines) != 3 or not all(
                isinstance(line, str) and line.strip() for line in lines
            ):
                continue
            label = Label.from_text(template, lines, quantity=2)
            validate_label(label, template)
            labels.append(label)
            seen.add(key)
    return labels, total - len(labels)


def import_inventory(source, template):
    """Prefer the structured inventory; retain explicit legacy Markdown parsing."""
    path = _source_path(source)
    if path.suffix.lower() in (".yaml", ".yml"):
        return labels_from_inventory(read_cable_inventory(path), template)
    return _import_legacy_port_map(path, template)


def _import_legacy_port_map(path, template):
    """Compatibility for existing callers; not used by the BES inventory GUI."""
    if template.lines != 3:
        raise ValueError("Select a three-line template before importing BES cables.")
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
