import unittest
from types import SimpleNamespace

from app.services.docling_pdf import document_pages
from app.services.document_processor import chunk_pages


def item(page, text="", rows=None):
    return SimpleNamespace(
        label="table" if rows else "text",
        prov=[SimpleNamespace(page_no=page)],
        text=text,
        data=SimpleNamespace(grid=[
            [SimpleNamespace(text=value) for value in row] for row in rows or []
        ]),
    )


class DoclingPagesTests(unittest.TestCase):
    def test_document_metadata_and_annual_rows(self):
        items = [
            item(2, "Intro"),
            item(2, rows=[
                ["Millions", "2021", "2020"],
                ["Sales", "120", "100"],
                ["Costs", "(40)", "(30)"],
                ["Income", "80", "70"],
            ]),
            item(2, "End"),
            item(5, "Text\x00after blank pages"),
        ]
        document = SimpleNamespace(iterate_items=lambda: [(i, 0) for i in items])
        pages = document_pages(document)
        self.assertEqual([p["page"] for p in pages], [2, 5])
        chunks = chunk_pages(pages, "report.pdf", chunk_size=75, overlap=0)
        self.assertEqual(chunks[0]["text"], "Intro")
        self.assertEqual(chunks[-2]["text"], "End")
        self.assertEqual(chunks[-1]["text"], "Text after blank pages")
        for i, chunk in enumerate(chunks):
            self.assertEqual(chunk["metadata"], {
                "document_name": "report.pdf", "chunk_index": i,
                "page": 5 if i == len(chunks) - 1 else 2,
            })
        self.assertEqual(len(chunks[1:-2]), 3)
        for chunk in chunks[1:-2]:
            self.assertIn("Millions | 2021 | 2020", chunk["text"])

    def test_non_financial_table_keeps_blank_cells(self):
        table = item(1, rows=[["Name", "Region", "ID"], ["Example", "", "42"]])
        pages = document_pages(SimpleNamespace(iterate_items=lambda: [(table, 0)]))
        self.assertIn("| Example |  | 42 |", pages[0]["text"])
