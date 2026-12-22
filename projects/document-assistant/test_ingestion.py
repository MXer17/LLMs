import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import ingest_pdfs
from app.services import ingestion


class IngestionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name in ("a.pdf", "b.PDF", "c.pdf"):
            (self.folder / name).write_bytes(b"%PDF-" + name.encode())
        self.docs = []
        self.enterContext(patch.object(ingest_pdfs, "get_documents", return_value=self.docs))
        self.enterContext(patch.object(ingest_pdfs, "UPLOAD_DIR", self.folder / "uploads"))
        self.store = self.enterContext(patch.object(ingest_pdfs, "store_document"))

    def test_dry_run_and_duplicates(self):
        (self.folder / "copy.pdf").write_bytes(b"%PDF-a.pdf")
        self.assertEqual(ingest_pdfs.run(self.folder), {"planned": 3, "duplicate": 1})
        self.store.assert_not_called()

    @patch("app.services.document_processor.convert_pdf")
    def test_pdf_nul_is_removed_before_embedding_and_insertion(self, convert):
        item = Mock(label="text", text="Net\x00sales", prov=[Mock(page_no=1)])
        convert.return_value.iterate_items.return_value = [(item, 0)]
        self.assertEqual(ingestion.extract_pdf_text("a.pdf")[0]["text"], "Net sales")

    def test_requires_explicit_bound_and_exact_scope(self):
        with self.assertRaises(ValueError):
            ingest_pdfs.run(self.folder, apply=True)
        with self.assertRaises(ValueError):
            ingest_pdfs.run(self.folder, apply=True, limit=1, only=["missing.pdf"])
        ingest_pdfs.run(self.folder, apply=True, limit=2, only=["c.pdf"])
        self.store.assert_called_once_with("c.pdf", b"%PDF-c.pdf")

    def test_resume_conflict_and_failure_isolation(self):
        uploads = self.folder / "uploads"
        uploads.mkdir()
        (uploads / "id.pdf").write_bytes(b"%PDF-a.pdf")
        self.docs.append(dict(name="b.PDF", stored_name="id.pdf", status="Indexed"))
        (self.folder / "d.pdf").write_bytes(b"%PDF-d")
        self.store.side_effect = [ValueError("bad PDF"), {}]
        counts = ingest_pdfs.run(self.folder, apply=True, limit=2)
        self.assertEqual(counts, {"duplicate": 1, "conflict": 1, "failed": 1, "indexed": 1})
        self.assertEqual(self.store.call_count, 2)

    def test_database_failure_removes_copy_and_exits_transaction_with_error(self):
        self.enterContext(patch.object(ingestion, "UPLOAD_DIR", self.folder / "uploads"))
        self.enterContext(patch.object(ingestion, "extract_pdf_text", return_value=[
            {"text": "content", "page": 1}
        ]))
        self.enterContext(patch.object(ingestion, "create_embeddings", return_value=[]))
        connection = self.enterContext(patch.object(ingestion, "get_connection"))
        with self.assertRaisesRegex(ValueError, "one embedding"):
            ingestion.store_document("a.pdf", b"%PDF-a.pdf")
        self.assertIs(connection.return_value.__exit__.call_args.args[0], ValueError)
        self.assertFalse(list((self.folder / "uploads").iterdir()))
        self.assertTrue((self.folder / "a.pdf").exists())
