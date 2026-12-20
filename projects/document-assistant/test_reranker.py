import json
import unittest
from unittest.mock import patch

import ollama

from app.services import reranker, retrieval


@patch.object(reranker.client, "chat")
class RerankerTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            {"text": str(i), "metadata": {"document_id": "doc", "chunk_index": i},
             "distance": 0.3}
            for i in range(1, 8)
        ]

    def test_promotes_selected_ids_and_preserves_remaining_order(self, chat):
        chat.return_value.message.content = '{"ids":[7,3,5,1,4]}'
        results = reranker.rerank("Question", self.items)
        self.assertEqual([r["text"] for r in results], list("7351426"))
        self.assertIs(results[0], self.items[6])
        self.assertEqual(self.items[0]["text"], "1")

    def test_invalid_output_preserves_hybrid_order(self, chat):
        for value in ("bad", "[]", "{}", None, *[
            json.dumps({"ids": ids}) for ids in (
                [1, 2], [1, 2, 3, 4, 4], [0, 2, 3, 4, 5], [1, 2, 3, 4, 8],
                [True, 2, 3, 4, 5], [[], 2, 3, 4, 5],
            )
        ]):
            with self.subTest(value=value), self.assertLogs(reranker.logger):
                chat.return_value.message.content = value
                self.assertIs(reranker.rerank("Question", self.items), self.items)

    def test_model_error_preserves_hybrid_order(self, chat):
        chat.side_effect = ollama.ResponseError("failed")
        with self.assertLogs(reranker.logger):
            self.assertIs(reranker.rerank("Question", self.items), self.items)

    def test_short_lists_skip_inference(self, chat):
        for items in ([], self.items[:1]):
            self.assertIs(reranker.rerank("Question", items), items)
        chat.assert_not_called()

    def test_reranks_once_after_fusion_and_can_be_disabled(self, chat):
        chat.return_value.message.content = '{"ids":[2,1]}'
        with patch.object(retrieval, "generate_search_queries", return_value=["Q", "rewrite"]), \
             patch.object(retrieval, "search_rankings", return_value={"vector": self.items[:2]}):
            with patch.object(retrieval.settings, "reranker_enabled", False):
                original = retrieval.retrieve_documents("Q")
            with patch.object(retrieval.settings, "reranker_enabled", True):
                ranked = retrieval.retrieve_documents("Q")
                self.assertEqual(retrieval.retrieve_documents("Q", use_reranker=False), original)
        chat.assert_called_once()
        self.assertEqual(ranked, original[::-1])
