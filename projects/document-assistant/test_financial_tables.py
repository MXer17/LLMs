import os
import unittest
from pathlib import Path
from unittest.mock import Mock

import pymupdf

from app.services.document_processor import chunk_pages
from app.services.docling_pdf import convert_pdf, document_pages
from app.services.financial_tables import find_annual_tables, format_table


class FinancialTableTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            ["(Millions)", "", "2019", "", "2018"],
            ["Net sales", "$", "12", "$", "10"],
            ["Costs", "", "(7)", "", "(5)"],
            ["Other", "", "", "", "2"],
        ]
        self.page = Mock()
        self.page.find_tables.return_value.tables = [Mock()]
        self.page.find_tables.return_value.tables[0].extract.return_value = self.rows
        self.text = "Intro\n(Millions) 2019 2018\nNet sales $ 12 $ 10\nCosts (7) (5)\nOther 2\nEnd"

    def chunks(self, size):
        page = {"page": 8, "text": self.text, "tables": find_annual_tables(self.page, self.text)}
        return chunk_pages([page], "a.pdf", chunk_size=size, overlap=0)

    def test_headers_repeat_and_rows_stay_whole(self):
        chunks = self.chunks(76)
        self.assertEqual([c["metadata"]["chunk_index"] for c in chunks], list(range(5)))
        self.assertTrue(all(c["metadata"]["page"] == 8 for c in chunks))
        self.assertEqual(chunks[0]["text"], "Intro")
        self.assertEqual(chunks[-1]["text"], "End")
        for chunk in chunks[1:-1]:
            self.assertTrue(chunk["text"].startswith("| (Millions) | 2019 | 2018 |"))
            self.assertLessEqual(len(chunk["text"]), 76)
        self.assertIn("| Net sales | $ 12 | $ 10 |", chunks[1]["text"])
        self.assertIn("| Costs | (7) | (5) |", chunks[2]["text"])
        self.assertIn("| Other |  | 2 |", chunks[3]["text"])

    def test_oversized_row_uses_plain_text(self):
        original = chunk_pages([{"page": 8, "text": self.text}], "a.pdf", 35, 0)
        self.assertEqual(self.chunks(35), original)

    def test_ambiguous_or_unmatched_layouts_are_preserved(self):
        self.assertIsNone(format_table([["Sales", "2018", "2018"], ["A", "1", "2"]]))
        for text in [self.text * 2, self.text.replace("12", "13")]:
            self.assertEqual(find_annual_tables(self.page, text), [])

    def test_prose_skips_detection(self):
        self.assertEqual(find_annual_tables(self.page, "Ordinary paragraph."), [])
        self.page.find_tables.assert_not_called()


class FinanceBenchTables(unittest.TestCase):
    def test_known_rows_in_local_filings(self):
        self._check_rows("pymupdf")

    @unittest.skipUnless(os.getenv("TEST_DOCLING_PDFS") == "1", "Requires local Docling weights")
    def test_docling_rows_in_local_filings(self):
        self._check_rows("docling")

    def _check_rows(self, parser):
        datasets = Path(__file__).resolve().parents[2] / "datasets"
        for root in (datasets, datasets / "datasets"):
            pdfs = root / "financebench/pdfs"
            if pdfs.is_dir():
                break
        else:
            self.skipTest("Local FinanceBench PDFs unavailable")

        cases = [
            (2016, 16, "2016 | 2015", "Net sales | $ 30,109 | $ 30,274"),
            (2018, 58, "2018 | 2017", "net | 8,738 | 8,866"),
            (2018, 60, "2018 | 2017", "(PP&E) | (1,577) | (1,373)"),
            (2019, 46, "2019 | 2018", "(PP&E) | $ (1,699) | $ (1,577)"),
            (2019, 58, "2019 | 2018", "net | 9,333 | 8,738"),
        ]
        for year, number, years, row in cases:
            filename = f"3M_{year}_10K.pdf"
            with self.subTest(filename=filename, page=number):
                if parser == "docling":
                    doc = convert_pdf(pdfs / filename, page_range=(number, number))
                    pages = document_pages(doc)
                else:
                    with pymupdf.open(pdfs / filename) as pdf:
                        page = pdf[number - 1]
                        text = page.get_text().strip()
                        tables = find_annual_tables(page, text)
                        pages = [{"page": number, "text": text, "tables": tables}]
                chunks = chunk_pages(pages, filename)
                self.assertTrue(all(c["metadata"]["page"] == number for c in chunks))
                hits = [chunk["text"] for chunk in chunks if row in chunk["text"]]
                self.assertEqual(len(hits), 1)
                self.assertIn(years, hits[0].replace("December 31, ", ""))
                self.assertIn("millions", hits[0].lower())
