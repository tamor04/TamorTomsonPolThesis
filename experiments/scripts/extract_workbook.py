#!/usr/bin/env python3
"""Extract the trial records from the source XLSX workbook into normalized CSV.

The implementation uses only the Python standard library so that the artifact
does not require Excel, pandas, or openpyxl. Cached values stored in the workbook
are read directly; the original workbook remains the authoritative source.
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile


ARTIFACT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKBOOK = ARTIFACT_ROOT / "data" / "ProofOfLocationExperiments.xlsx"
DEFAULT_OUTPUT = ARTIFACT_ROOT / "data" / "trials.csv"

SOURCE_FIELDS = [
    "trial_id",
    "test_point_label",
    "ground_truth_x",
    "ground_truth_y",
    "estimated_x",
    "estimated_y",
    "position_error_m",
    "num_witnesses",
    "quorum_met",
    "accepted",
    "rms_residual",
    "inside_zone",
    "timestamp_spread_s",
    "proof_latency_s",
    "rejection_reason",
    "position_error_p2_moved",
]

OUTPUT_FIELDS = [
    "location",
    "source_sheet",
    "source_row",
    "scenario",
    "workbook_phase",
    "mobility_segment",
    *SOURCE_FIELDS,
]

SCENARIO_BY_PHASE = {
    "Phase 2": "mobility",
    "Phase 3A": "malicious_range",
    # The workbook calls replay Phase 3B; the paper calls it Phase 4.
    "Phase 3B": "stale_replay",
}


def local_name(tag: str) -> str:
    """Return an XML tag or attribute name without its namespace."""
    return tag.rsplit("}", 1)[-1]


def first_descendant(node: ET.Element, name: str) -> ET.Element | None:
    for element in node.iter():
        if local_name(element.tag) == name:
            return element
    return None


def column_letters(cell_reference: str) -> str:
    match = re.match(r"[A-Z]+", cell_reference)
    if not match:
        raise ValueError(f"Invalid cell reference: {cell_reference}")
    return match.group(0)


def cell_value(cell: ET.Element, shared_strings: list[str]) -> str:
    value_element = first_descendant(cell, "v")
    value = "" if value_element is None or value_element.text is None else value_element.text
    if cell.attrib.get("t") == "s" and value:
        return shared_strings[int(value)]
    if cell.attrib.get("t") == "inlineStr":
        return "".join(
            element.text or ""
            for element in cell.iter()
            if local_name(element.tag) == "t"
        )
    return value


def load_shared_strings(archive: ZipFile) -> list[str]:
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    return [
        "".join(
            element.text or ""
            for element in item.iter()
            if local_name(element.tag) == "t"
        )
        for item in root
        if local_name(item.tag) == "si"
    ]


def workbook_sheets(archive: ZipFile) -> list[tuple[str, str]]:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    targets = {
        relationship.attrib["Id"]: relationship.attrib["Target"]
        for relationship in relationships
    }
    sheets_element = first_descendant(workbook, "sheets")
    if sheets_element is None:
        raise ValueError("Workbook contains no sheets")

    sheets: list[tuple[str, str]] = []
    for sheet in sheets_element:
        relationship_id = next(
            value
            for key, value in sheet.attrib.items()
            if local_name(key) == "id"
        )
        target = targets[relationship_id].lstrip("/")
        if not target.startswith("xl/"):
            target = f"xl/{target}"
        sheets.append((sheet.attrib["name"], target))
    return sheets


def phase_from_label(label: str) -> str:
    return label.split(" (", 1)[0]


def is_number(value: str) -> bool:
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


def normalize_boolean(value: str) -> str:
    if value == "1":
        return "true"
    if value == "0":
        return "false"
    return value


def extract_rows(workbook_path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with ZipFile(workbook_path) as archive:
        shared_strings = load_shared_strings(archive)
        for sheet_index, (sheet_name, target) in enumerate(workbook_sheets(archive), start=1):
            worksheet = ET.fromstring(archive.read(target))
            sheet_data = first_descendant(worksheet, "sheetData")
            if sheet_data is None or not list(sheet_data):
                continue

            source_rows = list(sheet_data)
            headers: dict[str, str] = {}
            for cell in source_rows[0]:
                if local_name(cell.tag) != "c":
                    continue
                headers[column_letters(cell.attrib["r"])] = cell_value(
                    cell, shared_strings
                )

            for source_row in source_rows[1:]:
                values: dict[str, str] = {}
                for cell in source_row:
                    if local_name(cell.tag) != "c":
                        continue
                    column = column_letters(cell.attrib["r"])
                    header = headers.get(column)
                    if header in SOURCE_FIELDS:
                        values[header] = cell_value(cell, shared_strings)

                if not values.get("trial_id"):
                    continue

                phase = phase_from_label(values["test_point_label"])
                if phase == "Phase 1":
                    scenario = "out_of_zone" if sheet_index == 5 else "nominal"
                else:
                    scenario = SCENARIO_BY_PHASE[phase]

                mobility_value = values.get("position_error_p2_moved", "")
                mobility_segment = ""
                if scenario == "mobility":
                    if is_number(mobility_value):
                        mobility_segment = "moved"
                    elif mobility_value.upper() == "MOVING":
                        mobility_segment = "transition"
                    else:
                        mobility_segment = "stationary"

                record = {
                    "location": f"L{sheet_index}",
                    "source_sheet": sheet_name,
                    "source_row": source_row.attrib["r"],
                    "scenario": scenario,
                    "workbook_phase": phase,
                    "mobility_segment": mobility_segment,
                }
                record.update({field: values.get(field, "") for field in SOURCE_FIELDS})
                for field in ("quorum_met", "accepted", "inside_zone"):
                    record[field] = normalize_boolean(record[field])
                rows.append(record)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workbook", type=Path, default=DEFAULT_WORKBOOK)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    rows = extract_rows(args.workbook)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} trial records to {args.output}")


if __name__ == "__main__":
    main()
