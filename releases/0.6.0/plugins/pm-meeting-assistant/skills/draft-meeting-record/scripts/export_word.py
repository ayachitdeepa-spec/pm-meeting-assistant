"""Export a successful PM Meeting Assistant finalization as an editable Word MOM."""

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
OFFICE_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
PACKAGE_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
WIDTH = 10080  # US Letter with 0.75-inch left and right margins.
ET.register_namespace("w", W)


def word(parent, name, **attributes):
    tag = f"{{{W}}}{name}"
    attrs = {f"{{{W}}}{key}": str(value) for key, value in attributes.items()}
    return ET.Element(tag, attrs) if parent is None else ET.SubElement(parent, tag, attrs)


def paragraph(parent, value, style=None, color=None):
    p = word(parent, "p")
    if style:
        word(word(p, "pPr"), "pStyle", val=style)
    # The gate escapes user-provided Markdown. Only its own emphasis markers are formatted.
    for index, fragment in enumerate(re.split(r"(?<!\\)\*\*", value)):
        if not fragment:
            continue
        run = word(p, "r")
        props = word(run, "rPr") if color or index % 2 else None
        if props is not None:
            if index % 2:
                word(props, "b")
            if color:
                word(props, "color", val=color)
        node = word(run, "t")
        node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        node.text = re.sub(r"\\([\\`*_{}\[\]<>#|!~])", r"\1", fragment)
    return p


def styles():
    root = word(None, "styles")
    for identifier, label, size, before, after, indent, outline in (
        ("Normal", "Normal", 22, 0, 105, 0, None),
        ("Title", "Title", 48, 0, 145, 0, None),
        ("Heading1", "heading 1", 27, 235, 100, 0, 0),
        ("Record", "Meeting record", 22, 0, 85, 200, None),
        ("RecordDetails", "Meeting record details", 20, 0, 85, 445, None),
        ("TableText", "Meeting table text", 20, 0, 40, 0, None),
        ("TableHeader", "Meeting table header", 20, 0, 25, 0, None),
    ):
        style = word(root, "style", type="paragraph", styleId=identifier)
        if identifier == "Normal":
            style.set(f"{{{W}}}default", "1")
        word(style, "name", val=label)
        if identifier != "Normal":
            word(style, "basedOn", val="Normal")
            word(style, "next", val="Normal")
        props = word(style, "pPr")
        if identifier in {"Title", "Heading1"}:
            word(props, "keepNext")
        word(props, "spacing", before=before, after=after, line=276, lineRule="auto")
        if indent:
            word(props, "ind", left=indent)
        if outline is not None:
            word(props, "outlineLvl", val=outline)
        runs = word(style, "rPr")
        word(runs, "rFonts", ascii="Arial", hAnsi="Arial")
        if identifier in {"Title", "Heading1", "TableHeader"}:
            word(runs, "b")
        word(runs, "color", val="FFFFFF" if identifier == "TableHeader" else "000000")
        word(runs, "sz", val=size)
    return root


def table(body, heading, rows):
    table = word(body, "tbl")
    props = word(table, "tblPr")
    word(props, "tblW", w=WIDTH, type="dxa")
    borders = word(props, "tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        word(borders, side, val="single", sz=6, color="D9D9D9")
    word(props, "tblLayout", type="fixed")
    margins = word(props, "tblCellMar")
    for side in ("top", "left", "bottom", "right"):
        word(margins, side, w=105, type="dxa")
    grid = word(table, "tblGrid")
    widths = (4040, 6040)
    for width in widths:
        word(grid, "gridCol", w=width)
    for index, cells in enumerate([([heading], ["Details"]), *rows]):
        row = word(table, "tr")
        if index == 0:
            word(word(row, "trPr"), "tblHeader")
        for width, paragraphs in zip(widths, cells):
            cell = word(row, "tc")
            properties = word(cell, "tcPr")
            word(properties, "tcW", w=width, type="dxa")
            if index % 2 == 0:
                word(properties, "shd", fill="263C52" if index == 0 else "F0F4F8", val="clear")
            word(properties, "vAlign", val="center")
            for value in paragraphs or [""]:
                paragraph(cell, value, "TableHeader" if index == 0 else "TableText",
                          color="FFFFFF" if index == 0 else None)


def render_sections(body, markdown):
    sections = [("", [])]
    for line in markdown.splitlines()[1:]:
        if line.startswith("## "):
            sections.append((line[3:], []))
        elif line.strip():
            sections[-1][1].append(line)

    paragraph(body, "Approved Meeting Minutes", "Title")
    for heading, contents in sections:
        if heading:
            paragraph(body, heading, "Heading1")
        if heading in {"Action items", "Risks"} and contents and all(
            line.startswith(("- ", "  - ")) for line in contents
        ) and contents[0].startswith("- "):
            rows = []
            for line in contents:
                if line.startswith("- "):
                    rows.append(([line[2:]], []))
                else:
                    rows[-1][1].append(line[4:])
            table(body, "Action" if heading == "Action items" else "Risk or assessment", rows)
            continue
        for line in contents:
            if line.startswith("  - "):
                paragraph(body, line[4:], "RecordDetails")
            elif line.startswith("- "):
                is_detail = heading == "Meeting details"
                paragraph(body, ("" if is_detail else "•  ") + line[2:], "Normal" if is_detail else "Record")
            else:
                paragraph(body, line)


def word_parts(markdown):
    document = word(None, "document")
    body = word(document, "body")
    render_sections(body, markdown)
    section = word(body, "sectPr")
    word(section, "pgSz", w=12240, h=15840)
    word(section, "pgMar", top=950, right=1080, bottom=950, left=1080, header=480, footer=480, gutter=0)
    content_types = ET.Element("Types", xmlns=CONTENT_TYPES)
    ET.SubElement(content_types, "Default", Extension="rels",
                  ContentType="application/vnd.openxmlformats-package.relationships+xml")
    ET.SubElement(content_types, "Default", Extension="xml", ContentType="application/xml")
    for part, content_type in (("document", "document.main"), ("styles", "styles")):
        ET.SubElement(content_types, "Override", PartName=f"/word/{part}.xml",
                      ContentType=f"application/vnd.openxmlformats-officedocument.wordprocessingml.{content_type}+xml")

    root_rel = ET.Element("Relationships", xmlns=PACKAGE_REL)
    ET.SubElement(root_rel, "Relationship", Id="rId1", Type=OFFICE_REL + "officeDocument", Target="word/document.xml")
    document_rel = ET.Element("Relationships", xmlns=PACKAGE_REL)
    ET.SubElement(document_rel, "Relationship", Id="rId1", Type=OFFICE_REL + "styles", Target="styles.xml")
    return {
        "[Content_Types].xml": content_types,
        "_rels/.rels": root_rel,
        "word/_rels/document.xml.rels": document_rel,
        "word/document.xml": document,
        "word/styles.xml": styles(),
    }


def export(payload, output):
    approval = payload.get("approval_record")
    markdown = payload.get("draft_mom")
    if not isinstance(approval, dict) or not isinstance(markdown, str) or not markdown.startswith("# Approved MOM\n"):
        raise ValueError("A successful approved meeting finalization is required.")
    revision = approval.get("review_revision")
    approved_hash = approval.get("mom_sha256")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{64}", revision):
        raise ValueError("A valid approved review revision is required.")
    if not isinstance(approved_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", approved_hash) or not hmac.compare_digest(
        approved_hash, hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    ):
        raise ValueError("Minutes differ from the approved content hash.")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", markdown):
        raise ValueError("Approved minutes contain characters that Word cannot represent.")
    if output.suffix.lower() != ".docx":
        raise ValueError("Choose an output path ending in .docx.")
    with tempfile.TemporaryDirectory(prefix=".mom-export-", dir=output.parent) as staging:
        staged = Path(staging) / "approved.docx"
        with ZipFile(staged, "w") as archive:
            for name, node in word_parts(markdown).items():
                archive.writestr(ZipInfo(name), ET.tostring(node, encoding="utf-8", xml_declaration=True),
                                 compress_type=ZIP_DEFLATED)
        content = staged.read_bytes()
        try:
            os.link(staged, output)
            status = "created"
        except FileExistsError:
            if output.is_symlink() or not output.is_file() or output.read_bytes() != content:
                raise ValueError("An existing file occupies this path. Choose a new output filename.") from None
            status = "reused"
    return {"status": status, "path": str(output.resolve()), "docx_sha256": hashlib.sha256(content).hexdigest(),
            "review_revision": revision}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        payload = json.load(sys.stdin.buffer)
        if not isinstance(payload, dict):
            raise ValueError("Approved meeting handoff must be a JSON object.")
        result = export(payload, args.output)
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
