import unittest

from evaluate_prefixes import fuse, normalize, ranks


class PrefixTests(unittest.TestCase):
    def test_cosine_and_fusion(self):
        chunks = [
            {"metadata": {"document_id": "a", "chunk_index": i}, "text": str(i)}
            for i in range(3)
        ]
        documents = normalize([[100, 0], [0, 1], [1, 1]])
        results = fuse(chunks, documents, ["a", "b"], [[2, 1], [1, 2]])
        self.assertEqual(results[0]["text"], "2")
        self.assertAlmostEqual(results[0]["rrf_score"], 2 / 61)
        self.assertAlmostEqual(results[0]["distance"], 1 - 3 / 10**0.5, places=6)

    def test_zero_vector_is_invalid(self):
        with self.assertRaises(ValueError):
            normalize([[0, 0]])

    def test_alternate_only_counts_toward_either(self):
        case = {
            "financebench_id": "financebench_id_04672",
            "doc_name": "3M_2018_10K",
            "evidence": [{"evidence_page_num": 57}],
        }
        alternate = {
            "metadata": {"document_name": "3M_2019_10K.pdf", "page": 58},
            "text": "Property, plant and equipment - net 9,333 8,738",
        }
        self.assertEqual(ranks(case, [alternate]), (None, 1, 1))
        self.assertEqual(ranks(case, []), (None, None, None))
