#!/usr/bin/env python3
"""Regression checks for the DOCX batch extractor."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORD_NS = "http:" + "//schemas.openxmlformats.org/wordprocessingml/2006/main"


def load_extractor():
    path = ROOT / "scripts" / "extract_docx_batch.py"
    spec = importlib.util.spec_from_file_location("extract_docx_batch", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ExtractDocxBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.extractor = load_extractor()

    def test_01_paragraph_and_table_order_is_preserved(self) -> None:
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
        <w:document xmlns:w="{WORD_NS}">
          <w:body>
            <w:p><w:r><w:t>before</w:t></w:r></w:p>
            <w:tbl><w:tr>
              <w:tc><w:p><w:r><w:t>A</w:t></w:r></w:p></w:tc>
              <w:tc><w:p><w:r><w:t>B</w:t></w:r></w:p></w:tc>
            </w:tr></w:tbl>
            <w:p><w:r><w:t>after</w:t></w:r></w:p>
          </w:body>
        </w:document>""".encode()
        self.assertEqual(
            self.extractor.extract_blocks(xml),
            ["before", "A | B", "after"],
        )

    def test_02_tabs_and_breaks_are_retained(self) -> None:
        xml = f"""<w:document xmlns:w="{WORD_NS}">
          <w:body><w:p><w:r><w:t>left</w:t><w:tab/><w:t>right</w:t><w:br/><w:t>end</w:t></w:r></w:p></w:body>
        </w:document>""".encode()
        self.assertEqual(
            self.extractor.extract_blocks(xml),
            ["left\tright\nend"],
        )

    def test_03_unsafe_filename_characters_are_removed(self) -> None:
        self.assertEqual(
            self.extractor.safe_stem("a<b>?g*.docx"),
            "a_b__g_",
        )

    def test_04_hashes_comments_and_revisions_are_recorded(self) -> None:
        document = f"""<w:document xmlns:w="{WORD_NS}">
          <w:body><w:p><w:ins><w:r><w:t>kept</w:t></w:r></w:ins></w:p><w:del><w:r><w:delText>old</w:delText></w:r></w:del></w:body>
        </w:document>""".encode()
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "sample.docx"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", document)
                archive.writestr("word/comments.xml", b"<comments/>")
            text, metadata = self.extractor.inspect_docx(path)
        self.assertEqual(text, "kept\n")
        self.assertTrue(metadata["comments_present"])
        self.assertEqual(metadata["tracked_insertions"], 1)
        self.assertEqual(metadata["tracked_deletions"], 1)
        self.assertEqual(len(metadata["original_sha256"]), 64)
        self.assertEqual(len(metadata["text_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
