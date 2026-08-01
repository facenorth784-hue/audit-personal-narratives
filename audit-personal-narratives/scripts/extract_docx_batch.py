#!/usr/bin/env python3
"""Extract a directory of DOCX files into auditable UTF-8 text assets.

The extractor preserves document order for paragraphs and tables, records
hashes and revision/comment signals, and never modifies the source files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


WORD_NS = "http:" + "//schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": WORD_NS}
XML_SPACE = "{" + "http:" + "//www.w3.org/XML/1998/namespace}space"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_stem(name: str) -> str:
    stem = Path(name).stem
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", stem).strip(" .")
    return cleaned[:160] or "untitled"


def node_text(node: ET.Element) -> str:
    parts: list[str] = []
    for child in node.iter():
        local = child.tag.rsplit("}", 1)[-1]
        if local == "t":
            value = child.text or ""
            if child.attrib.get(XML_SPACE) == "preserve":
                parts.append(value)
            else:
                parts.append(value.strip())
        elif local == "tab":
            parts.append("\t")
        elif local in {"br", "cr"}:
            parts.append("\n")
    return "".join(parts).strip()


def extract_blocks(document_xml: bytes) -> list[str]:
    root = ET.fromstring(document_xml)
    body = root.find("w:body", NS)
    if body is None:
        return []

    blocks: list[str] = []
    for child in body:
        local = child.tag.rsplit("}", 1)[-1]
        if local == "p":
            text = node_text(child)
            if text:
                blocks.append(text)
        elif local == "tbl":
            rows: list[str] = []
            for row in child.findall(".//w:tr", NS):
                cells = [node_text(cell) for cell in row.findall("./w:tc", NS)]
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                blocks.append("\n".join(rows))
    return blocks


def inspect_docx(path: Path) -> tuple[str, dict[str, object]]:
    original = path.read_bytes()
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        document_xml = archive.read("word/document.xml")
        blocks = extract_blocks(document_xml)
        comments_present = "word/comments.xml" in names
        document_root = ET.fromstring(document_xml)
        tracked_insertions = sum(
            1 for node in document_root.iter()
            if node.tag.rsplit("}", 1)[-1] == "ins"
        )
        tracked_deletions = sum(
            1 for node in document_root.iter()
            if node.tag.rsplit("}", 1)[-1] == "del"
        )

    text = "\n\n".join(blocks).strip() + "\n"
    encoded = text.encode("utf-8")
    metadata = {
        "title": path.stem,
        "original_filename": path.name,
        "original_sha256": sha256_bytes(original),
        "text_sha256": sha256_bytes(encoded),
        "original_bytes": len(original),
        "text_bytes": len(encoded),
        "block_count": len(blocks),
        "comments_present": comments_present,
        "tracked_insertions": tracked_insertions,
        "tracked_deletions": tracked_deletions,
    }
    return text, metadata


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--batch-id", required=True)
    parser.add_argument("--asset-prefix", required=True)
    parser.add_argument("--designation", default="tool_reference")
    args = parser.parse_args()

    source = args.source.resolve()
    output = args.output.resolve()
    text_dir = output / "text"
    text_dir.mkdir(parents=True, exist_ok=True)

    paths = sorted(source.glob("*.docx"), key=lambda p: p.name.casefold())
    assets: list[dict[str, object]] = []
    used_names: set[str] = set()

    for index, path in enumerate(paths, start=1):
        text, metadata = inspect_docx(path)
        base_name = safe_stem(path.name)
        candidate = base_name
        suffix = 2
        while candidate.casefold() in used_names:
            candidate = f"{base_name}-{suffix}"
            suffix += 1
        used_names.add(candidate.casefold())
        text_name = f"{index:03d}-{candidate}.txt"
        (text_dir / text_name).write_text(text, encoding="utf-8", newline="\n")
        metadata["asset_id"] = f"{args.asset_prefix}.{index:03d}"
        metadata["text_filename"] = text_name
        assets.append(metadata)

    manifest = {
        "schema_version": "0.2",
        "batch_id": args.batch_id,
        "source_directory": str(source),
        "designation_by_product_owner": args.designation,
        "file_count": len(assets),
        "total_original_bytes": sum(int(a["original_bytes"]) for a in assets),
        "total_text_bytes": sum(int(a["text_bytes"]) for a in assets),
        "originals_modified": False,
        "extraction_method": "OOXML block-order paragraph-and-table text extraction",
        "assets": assets,
    }
    (output / "extraction-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
