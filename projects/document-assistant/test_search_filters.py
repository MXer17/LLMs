import unittest
from unittest.mock import call, patch
from uuid import uuid4

from pydantic import ValidationError

from app.main import ChatRequest, chat
from app.services import rag, retrieval


class SearchFilterTests(unittest.TestCase):
    def test_invalid_filters_rejected(self):
        for filters in (
            {"document_ids": []}, {"document_ids": ["bad-id"]},
            {"page": 0}, {"page": True}, {"pages": [58]},
        ):
            with self.subTest(filters=filters), self.assertRaises(ValidationError):
                ChatRequest(question="Sales?", filters=filters)

    @patch.object(retrieval, "generate_search_queries", return_value=["Sales?", "Revenue"])
    @patch.object(retrieval, "search_rankings", return_value={"vector": [], "full_text": []})
    @patch.object(rag, "generate_response")
    def test_every_rewrite_stays_in_scope_even_on_miss(self, generate, search, rewrite):
        ids = [uuid4(), uuid4()]
        request = ChatRequest(
            question="Sales?",
            filters={"document_ids": list(map(str, ids)), "page": 58},
        )
        self.assertEqual(request.filters.document_ids, ids)
        self.assertEqual(chat(request).answer, rag.NO_ANSWER)
        self.assertEqual(search.call_args_list, [
            call("Sales?", limit=10, filters=request.filters),
            call("Revenue", limit=10, filters=request.filters),
        ])
        generate.assert_not_called()

    @patch.object(retrieval, "generate_search_queries", return_value=["2018 sales"])
    @patch.object(retrieval, "search_rankings", return_value={"vector": [], "full_text": []})
    def test_year_alone_does_not_restrict_filings(self, search, rewrite):
        chat(ChatRequest(question="2018 sales"))
        search.assert_called_once_with("2018 sales", limit=10, filters=None)
