import unittest

from app.services.retrieval import fuse_rankings


def chunk(index, distance):
    return {
        "text": f"Passage {index}",
        "metadata": {"document_id": "report", "chunk_index": index},
        "distance": distance,
    }


class HybridTests(unittest.TestCase):
    def test_independent_ranks_and_unique_query_count(self):
        results = fuse_rankings({
            "sales": {
                "vector": [chunk(1, .1), chunk(2, .3)],
                "full_text": [chunk(2, .3), chunk(3, .4)],
            },
            "revenue": {"vector": [], "full_text": [chunk(2, .2)]},
        })
        self.assertEqual(len(results), 3)
        best = results[0]
        self.assertEqual(best["text"], "Passage 2")
        self.assertAlmostEqual(best["rrf_score"], 1 / 62 + 2 / 61)
        self.assertEqual(best["distance"], .2)
        self.assertEqual(best["matched_queries"], ["sales", "revenue"])
        self.assertEqual(best["matched_methods"], ["vector", "full_text"])
        self.assertEqual(results[-1]["matched_methods"], ["full_text"])

    def test_empty_keyword_list_preserves_vector_ranking(self):
        vectors = [chunk(1, .1), chunk(2, .2)]
        rankings = {"question": {"vector": vectors, "full_text": []}}
        results = fuse_rankings(rankings, final_limit=1, rrf_k=10)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["rrf_score"], 1 / 11)
        self.assertEqual(results[0]["matched_methods"], ["vector"])
