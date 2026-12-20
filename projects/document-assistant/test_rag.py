import unittest
from unittest.mock import patch

from app.services import rag


def passage(page, text, distance=0.3):
    return {
        "metadata": {"document_name": "report.pdf", "page": page},
        "text": text,
        "distance": distance,
    }


@patch.object(rag, "generate_response")
@patch.object(rag, "retrieve_documents")
class RagTests(unittest.TestCase):
    def test_cites_evidence_below_top_five(self, retrieve, generate):
        retrieve.return_value = [passage(i, "Other") for i in range(1, 7)]
        retrieve.return_value.append(passage(7, "Annual sales\n  42"))
        generate.return_value = '{"answer":"42","evidence":"Annual sales 42"}'
        answer = rag.answer_from_documents("Sales?")
        retrieve.assert_called_once_with("Sales?", filters=None)
        self.assertIn("Annual sales 42", generate.call_args.args[0])
        self.assertEqual(answer, "42\n\n[Source: report.pdf, Page: 7]")

    def test_rejects_missing_or_ambiguous_quotes(self, retrieve, generate):
        retrieve.return_value = [passage(1, "Sales"), passage(2, "Sales")]
        for response in (
            "invalid", "{}", '{"answer":"42","evidence":"Sales 42"}',
            '{"answer":"42","evidence":"Sales"}',
        ):
            with self.subTest(response=response):
                generate.return_value = response
                self.assertEqual(rag.answer_from_documents("Sales?"), rag.NO_ANSWER)

    def test_skips_generation_when_all_results_filtered(self, retrieve, generate):
        retrieve.return_value = [passage(1, "Sales", 0.61)]
        self.assertEqual(rag.answer_from_documents("Sales?"), rag.NO_ANSWER)
        generate.assert_not_called()
