import unittest

from evaluate_financebench import evidence_rank, metrics


class BaselineTests(unittest.TestCase):
    def test_rank_requires_the_row_in_the_reference_filing_and_page(self):
        def chunk(name, page, text):
            return {"metadata": {"document_name": name, "page": page}, "text": text}

        results = [
            chunk("later.pdf", 2, "Sales 42"),
            chunk("target.pdf", 3, "Sales 42"),
            chunk("target.pdf", 2, "Other 42"),
            chunk("target.pdf", 2, "Sales\n 42"),
        ]
        self.assertEqual(evidence_rank(results, "target.pdf", 2, "Sales 42"), 4)
        self.assertIsNone(evidence_rank(results[:3], "target.pdf", 2, "Sales 42"))

    def test_cutoffs_and_misses(self):
        scores = metrics([5, 10, 15, None])
        self.assertEqual(scores["Recall@5"], 0.25)
        self.assertEqual(scores["Recall@10"], 0.5)
        self.assertEqual(scores["Recall@15"], 0.75)
        self.assertAlmostEqual(scores["MRR@15"], (1/5 + 1/10 + 1/15) / 4)

    def test_markdown_cell_separator(self):
        result = {
            "metadata": {"document_name": "report.pdf", "page": 2},
            "text": "| Sales | 42 | 38 |",
        }
        self.assertEqual(evidence_rank([result], "report.pdf", 2, "Sales 42"), 1)
