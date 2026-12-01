"""Editable Excel interchange for a single approved PM Meeting Assistant project."""

from argparse import ArgumentParser
from datetime import date, timedelta
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile
import json
import os
import re
import sys
from xml.etree import ElementTree as ET

from project_context import validate_session
from project_registers import SCHEMA, require, snapshot, text, valid_record_id


MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOC_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
SHEETS = {
    "action": "Action Register", "risk": "Risk Register", "issue": "Issue Register",
    "decision": "Decision Log", "dependency": "Dependency Register",
    "open_question": "Open Questions Register", "change_request": "Change Request Register",
}
META = "Register Metadata"
HISTORY = "Change History"
EXCEL_ESCAPE = re.compile(r"_x([0-9a-fA-F]{4})_", re.I)
VERSION = "1"
MAX_WORKBOOK_BYTES = 20 * 1024 * 1024
MAX_EXPANDED_BYTES = 64 * 1024 * 1024
MAX_ROWS = 20000
MAX_COLUMNS = 256
MAX_CELL = 32767
COMMON_FIELDS = ("id", "description", "owner", "status")
READ_ONLY_FIELDS = ("created_date", "last_updated")
ALIASES = {
    "action_id": "id", "risk_id": "id", "issue_id": "id", "decision_id": "id",
    "dependency_id": "id", "question_id": "id", "change_request_id": "id",
    "action_description": "description", "risk_description": "description",
    "issue_description": "description", "decision": "description",
    "dependency_description": "description", "question": "description",
    "change_request_description": "description", "pm_confirmed_owner": "owner",
    "source_meeting_reference": "source_reference", "source_statement_reference": "extra:source_statement_reference",
    "last_updated_date": "last_updated", "record_id": "id", "risk_owner": "owner",
    "target_review_date": "extra:target_review_date", "target_resolution_date": "target_resolution_date",
    "decision_maker_or_authority": "decision_maker", "response_required_by_date": "response_required_by",
    "question_description": "description", "dependency": "description",
    "change_request": "description", "date_required": "required_by_date",
}
DATE_FIELDS = {
    "due_date", "target_resolution_date", "required_by_date", "decision_date", "response_required_by",
}
# Historical/system values in an editable workbook cannot overwrite approved history.
PROVENANCE_FIELDS = ("source_reference", "related_risk_id")


def qualified(namespace, name):
    return f"{{{namespace}}}{name}"


def xml_bytes(element):
    return ET.tostring(element, encoding="utf-8", xml_declaration=True)


def column_name(index):
    value = ""
    while index:
        index, digit = divmod(index - 1, 26)
        value = chr(65 + digit) + value
    return value


def column_index(address):
    match = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]*)", address)
    require(match is not None, "Excel workbook contains an invalid cell address.")
    index = 0
    for char in match[1]:
        index = index * 26 + ord(char) - 64
    require(index <= MAX_COLUMNS, "Excel register has too many columns.")
    return index - 1


def check_cell(value):
    require(len(value) <= MAX_CELL, "A register cell exceeds Excel's text limit.")
    require(not re.search(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", value),
            "A register cell contains characters Excel cannot store.")


def encode_text(value):
    return EXCEL_ESCAPE.sub(lambda match: "_x005F_" + match[0][1:], value)


def decode_text(value):
    return EXCEL_ESCAPE.sub(lambda match: chr(int(match[1], 16)), value)


def sheet_xml(rows):
    namespace = {"xmlns": MAIN}
    sheet = ET.Element("worksheet", namespace)
    views = ET.SubElement(sheet, "sheetViews")
    view = ET.SubElement(views, "sheetView", workbookViewId="0")
    ET.SubElement(view, "pane", ySplit="1", topLeftCell="A2", activePane="bottomLeft", state="frozen")
    cols = ET.SubElement(sheet, "cols")
    if rows:
        for index, header in enumerate(rows[0], 1):
            width = 48 if header == "description" else max(16, min(len(header) + 4, 36))
            ET.SubElement(cols, "col", min=str(index), max=str(index), width=str(width), customWidth="1")
    data = ET.SubElement(sheet, "sheetData")
    for row_index, row in enumerate(rows, 1):
        element = ET.SubElement(data, "row", r=str(row_index))
        for col_index, value in enumerate(row, 1):
            check_cell(value)
            if value:
                cell = ET.SubElement(element, "c", r=f"{column_name(col_index)}{row_index}", t="inlineStr")
                inline = ET.SubElement(cell, "is")
                ET.SubElement(inline, "t", {"xml:space": "preserve"}).text = encode_text(value)
    if rows and rows[0]:
        ET.SubElement(sheet, "autoFilter", ref=f"A1:{column_name(len(rows[0]))}{len(rows)}")
    return xml_bytes(sheet)


def write_xlsx(path, sheets):
    """Write a standard workbook with plain text cells so formulas never execute."""
    package = ET.Element("Relationships", {"xmlns": REL})
    ET.SubElement(package, "Relationship", Id="rId1", Type=f"{DOC_REL}/officeDocument", Target="xl/workbook.xml")
    types = ET.Element("Types", {"xmlns": TYPES})
    ET.SubElement(types, "Default", Extension="rels", ContentType="application/vnd.openxmlformats-package.relationships+xml")
    ET.SubElement(types, "Default", Extension="xml", ContentType="application/xml")
    ET.SubElement(types, "Override", PartName="/xl/workbook.xml",
                  ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml")
    workbook = ET.Element("workbook", {"xmlns": MAIN, "xmlns:r": DOC_REL})
    ET.SubElement(ET.SubElement(workbook, "bookViews"), "workbookView")
    book_sheets = ET.SubElement(workbook, "sheets")
    relations = ET.Element("Relationships", {"xmlns": REL})
    files = {"_rels/.rels": xml_bytes(package)}
    for index, (title, rows) in enumerate(sheets.items(), 1):
        require(len(rows) <= MAX_ROWS and all(len(row) <= MAX_COLUMNS for row in rows),
                "The register workbook exceeds the supported row or column limit.")
        relation, name = f"rId{index}", f"worksheets/sheet{index}.xml"
        ET.SubElement(book_sheets, "sheet", {"name": title, "sheetId": str(index), "r:id": relation})
        ET.SubElement(relations, "Relationship", Id=relation, Type=f"{DOC_REL}/worksheet", Target=name)
        ET.SubElement(types, "Override", PartName=f"/xl/{name}",
                      ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml")
        files[f"xl/{name}"] = sheet_xml(rows)
    files.update({
        "xl/workbook.xml": xml_bytes(workbook),
        "xl/_rels/workbook.xml.rels": xml_bytes(relations),
        "[Content_Types].xml": xml_bytes(types),
    })
    require(sum(map(len, files.values())) <= MAX_EXPANDED_BYTES, "The register workbook exceeds the supported size.")
    with TemporaryDirectory(prefix=".register-workbook-", dir=path.parent) as directory:
        output = Path(directory) / "register.xlsx"
        with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        os.link(output, path)  # Atomically publish without replacing an existing workbook.


def read_xml(archive, name):
    data = archive.read(name)
    # OOXML data read here is UTF-8 or UTF-16 XML. DTDs are unnecessary.
    require(not re.search(br"<!\s*(?:DOCTYPE|ENTITY)", data.replace(b"\x00", b""), re.I),
            "Excel register XML contains unsupported declarations.")
    return ET.fromstring(data)


def cell_value(cell, strings):
    require(cell.find(qualified(MAIN, "f")) is None, "Register worksheets must contain values only. Remove formulas.")
    kind = cell.get("t", "n")
    value = cell.findtext(qualified(MAIN, "v"), default="")
    if kind == "inlineStr":
        return decode_text("".join(node.text or "" for node in cell.iter(qualified(MAIN, "t")))), kind
    if kind == "s":
        require(value.isdecimal() and int(value) < len(strings), "Invalid Excel shared text reference.")
        return strings[int(value)], kind
    require(kind in ("n", "b", "d", "str"), "Unsupported cell value in register worksheet.")
    if kind == "b":
        return ("TRUE" if value == "1" else "FALSE") if value else "", kind
    return value, kind


def read_sheet(archive, path, strings):
    sheet = read_xml(archive, path)
    data = sheet.find(qualified(MAIN, "sheetData"))
    require(data is not None and len(data) <= MAX_ROWS, "Invalid or oversized register sheet.")
    rows = []
    previous = 0
    for row in data:
        raw_index = row.get("r", "")
        require(raw_index.isdecimal() and previous < int(raw_index) <= 1048576, "Invalid Excel row index.")
        index = int(raw_index)
        previous = index
        cells = {}
        for cell in row.findall(qualified(MAIN, "c")):
            column = column_index(cell.get("r", ""))
            require(column not in cells, "Excel row repeats a cell address.")
            value, kind = cell_value(cell, strings)
            check_cell(value)
            if value:
                cells[column] = (value, kind)
        if cells:
            rows.append((index, cells))
    return rows


def header_key(value):
    return re.sub(r"[^a-z0-9]+", "_", value.strip().casefold()).strip("_")


def read_xlsx(path):
    require(path.suffix.casefold() == ".xlsx", "Use an .xlsx register workbook.")
    require(path.stat().st_size <= MAX_WORKBOOK_BYTES, "Excel register workbook exceeds the supported size.")
    with ZipFile(path) as archive:
        members = archive.infolist()
        require(len(members) <= 1000 and sum(item.file_size for item in members) <= MAX_EXPANDED_BYTES,
                "Expanded Excel register workbook exceeds the supported size.")
        names = set(archive.namelist())
        require(len(names) == len(members), "Excel workbook repeats a package part.")
        workbook = read_xml(archive, "xl/workbook.xml")
        rels = read_xml(archive, "xl/_rels/workbook.xml.rels")
        targets = {rel.get("Id"): rel for rel in rels if rel.get("Type", "").endswith("/worksheet")}
        strings = []
        if "xl/sharedStrings.xml" in names:
            root = read_xml(archive, "xl/sharedStrings.xml")
            strings = [decode_text("".join(node.text or "" for node in item.iter(qualified(MAIN, "t")))) for item in root]
        props = workbook.find(qualified(MAIN, "workbookPr"))
        epoch_1904 = props is not None and props.get("date1904") in ("true", "1")
        expected = {header_key(title): title for title in SHEETS.values()}
        expected.update({header_key(META): META, "actions": SHEETS["action"], "risks": SHEETS["risk"],
                         "issues": SHEETS["issue"], "decisions": SHEETS["decision"],
                         "dependencies": SHEETS["dependency"], "open_questions": SHEETS["open_question"],
                         "change_requests": SHEETS["change_request"]})
        result = {}
        for sheet in workbook.findall(f"./{qualified(MAIN, 'sheets')}/{qualified(MAIN, 'sheet')}"):
            title = expected.get(header_key(sheet.attrib["name"]))
            if title is None:
                continue
            require(title not in result, f"Workbook repeats the {title} worksheet.")
            relation = targets.get(sheet.get(qualified(DOC_REL, "id")))
            require(relation is not None and relation.get("TargetMode") != "External", "Invalid worksheet link.")
            raw_target = relation.attrib["Target"]
            target = PurePosixPath(raw_target.lstrip("/") if raw_target.startswith("/") else f"xl/{raw_target}")
            require(".." not in target.parts and target.parts[0] == "xl", "Invalid worksheet location.")
            result[title] = read_sheet(archive, str(target), strings)
        return result, epoch_1904


def export_workbook(session, project_id, path):
    validate_session(session)
    require(path.suffix.casefold() == ".xlsx", "Export requires an .xlsx filename.")
    current = snapshot(session, project_id)
    project = session["projects"][project_id]
    sheets = {}
    history = [["Register", "Record ID", "Changed", "Approved by", "Review revision",
                "Previous", "Updated", "Source", "Evidence", "Reason"]]
    for kind, title in SHEETS.items():
        records = current["book"][kind]
        extras = sorted({field for record in records.values() for field in record.get("extra_fields", {})})
        fields = (*COMMON_FIELDS, *SCHEMA[kind][1], *READ_ONLY_FIELDS, *PROVENANCE_FIELDS)
        rows = [[*fields, *(f"extra:{field}" for field in extras)]]
        for record in records.values():
            row = [record.get(field, "") for field in fields]
            row = [entry if isinstance(entry, str) else json.dumps(entry, ensure_ascii=False) for entry in row]
            rows.append([*row, *(record.get("extra_fields", {}).get(field, "") for field in extras)])
            for entry in record["history"]:
                history.append([title, record["id"], entry.get("changed_at", ""), entry.get("approver", ""),
                                entry.get("review_revision", ""),
                                *(json.dumps(entry.get(key), ensure_ascii=False)
                                  for key in ("previous", "updated", "source_reference", "evidence")),
                                entry.get("reason", "")])
        sheets[title] = rows
    sheets[HISTORY] = history
    sheets[META] = [
        ["Field", "Value"], ["format_version", VERSION], ["project_name", project["context"]["name"]["value"]],
        *([key, current["base"][key]] for key in ("project_id", "context_revision", "register_revision", "mode")),
    ]
    write_xlsx(path, sheets)
    return {"workbook": str(path), "project_id": project_id, "register_count": len(SHEETS)}


def cell_text(field, value, kind, epoch_1904):
    if field in DATE_FIELDS and kind == "n" and value.isdecimal():
        day = int(value)
        require(day <= 2957003, "Register contains an out-of-range Excel date.")
        if not epoch_1904:
            require(day != 60, "Excel's fictitious date 29 February 1900 cannot be imported.")
        origin = date(1904, 1, 1) if epoch_1904 else date(1899, 12, 31 if day < 60 else 30)
        return (origin + timedelta(days=day)).isoformat()
    if field in DATE_FIELDS and kind == "d":
        return value.split("T", 1)[0]
    return value


def import_columns(kind, header):
    editable = set(COMMON_FIELDS) | set(SCHEMA[kind][1])
    columns = {}
    for col, (label, _) in header.items():
        key = header_key(label)
        require(key, "A register header must contain readable text.")
        if label.casefold().startswith("extra:"):
            field = "extra:" + label[6:].strip()
            require(text(field[6:]), "Additional columns must have names.")
        else:
            field = ALIASES.get(key, key)
            if field not in editable and field not in READ_ONLY_FIELDS + PROVENANCE_FIELDS and not field.startswith("extra:"):
                field = "extra:" + label.strip()
        require(field.casefold() not in {item.casefold() for item in columns.values()}, "Register has duplicate column names.")
        columns[col] = field
    require("description" in columns.values(), "Each register sheet needs a Description column.")
    return columns


def import_operations(kind, title, rows, records, bound, epoch_1904):
    if not rows:
        return [], set()
    header_index, header = rows[0]
    require(header_index == 1, f"{title} must have its column headings in row 1.")
    columns = import_columns(kind, header)
    rows_seen = set()
    matches = {key.casefold(): key for key in records}
    proposals = []
    for row_index, cells in rows[1:]:
        require(cells.keys() <= columns.keys(), f"{title} row {row_index} has data without headings.")
        row = {columns[col]: cell_text(columns[col], *cell, epoch_1904) for col, cell in cells.items()}
        identifier = row.pop("id", "").strip()
        require(not identifier or valid_record_id(identifier), f"{title} row {row_index} has an invalid record ID.")
        require(not identifier or identifier.casefold() not in rows_seen, f"{title} repeats record ID {identifier}.")
        if identifier:
            rows_seen.add(identifier.casefold())
        current_id = matches.get(identifier.casefold())
        require(not current_id or current_id == identifier, f"{title} must preserve the exact case of {current_id}.")
        current = records.get(current_id, {})
        values = {field: value for field, value in row.items()
                  if not field.startswith("extra:") and field not in READ_ONLY_FIELDS + PROVENANCE_FIELDS
                  and value != current.get(field)}
        extras = {field[6:]: value for field, value in row.items() if field.startswith("extra:")
                  and value != current.get("extra_fields", {}).get(field[6:])}
        if not bound and not current_id:
            for field in READ_ONLY_FIELDS + PROVENANCE_FIELDS:
                if field in row:
                    extras.setdefault(f"Imported {field}", row[field])
        if not values and not extras:
            continue
        require(bound or not current_id, f"{title} row {row_index} matches an existing ID. Export a fresh bound workbook to update it.")
        require(current_id or text(values.get("description")), f"{title} row {row_index} needs a description.")
        evidence = f"{title} row {row_index}: " + json.dumps({**({"id": identifier} if identifier else {}), **row},
                                                            ensure_ascii=False, sort_keys=True)
        operation = {
            "register": kind, "operation": "update" if current_id else "create", "values": values,
            "evidence": [evidence], "disposition": "pending", "source_locator": {"section": f"{title}, row {row_index}"},
        }
        if current_id:
            operation["record_id"] = current_id
        elif identifier:
            operation["import_id"] = identifier
        if extras:
            operation["extra_fields"] = extras
        proposals.append(operation)
    return proposals, rows_seen


def import_workbook(session, project_id, path):
    validate_session(session)
    current = snapshot(session, project_id)
    sheets, epoch_1904 = read_xlsx(path)
    bound = META in sheets
    if bound:
        rows = sheets.pop(META)
        require(bool(rows) and {key: cell[0] for key, cell in rows[0][1].items()} == {0: "Field", 1: "Value"},
                "Invalid register metadata headers.")
        metadata = {}
        for _, row in rows[1:]:
            require(row.keys() == {0, 1} and row[0][0] not in metadata, "Invalid register metadata.")
            metadata[row[0][0]] = row[1][0]
        require(metadata.get("format_version") == VERSION, "Unsupported register workbook version.")
        require(all(metadata.get(key) == current["base"][key] for key in ("project_id", "mode")),
                "Workbook belongs to another project or mode.")
        require(all(metadata.get(key) == current["base"][key] for key in ("context_revision", "register_revision")),
                "Workbook is stale. Export the current register workbook and reapply the proposed changes.")
    require(bool(sheets), "Workbook has no supported register worksheets.")
    operations = []
    omitted = {}
    for kind, title in SHEETS.items():
        records = current["book"][kind]
        additions, seen = import_operations(kind, title, sheets.get(title, []), records, bound, epoch_1904)
        operations.extend(additions)
        missing = [record_id for record_id in records if record_id.casefold() not in seen]
        if bound and missing:
            omitted[kind] = missing
    for index, operation in enumerate(operations, 1):
        operation["id"] = f"U{index:02d}"
    project = session["projects"][project_id]
    review = {
        "project_name": project["context"]["name"]["value"],
        "meeting_content": "\n".join(operation["evidence"][0] for operation in operations) or "No register differences.",
        "findings": [],
        "register_base": current["base"],
        "register_source": {"kind": "document", "format": "xlsx", "label": path.name},
        "register_operations": operations,
    }
    return {"review": review, "omitted_records": omitted}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("export", "import"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        payload = json.load(sys.stdin)
        action = export_workbook if args.command == "export" else import_workbook
        result = action(payload["session"], payload["project_id"], args.path)
        json.dump(result, sys.stdout, ensure_ascii=False)
        print()
    except (OSError, ValueError, TypeError, KeyError, OverflowError, BadZipFile, ET.ParseError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
