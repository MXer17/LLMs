"""Sequential PDF import. Dry run by default. Run one importer at a time."""

import argparse
import hashlib
from collections import Counter
from pathlib import Path

from app.services.document_repository import get_documents
from app.services.ingestion import MAX_FILE_SIZE, UPLOAD_DIR, store_document


def inventory():
    names = set()
    hashes = set()
    for doc in get_documents():
        names.add(doc["name"].casefold())
        if doc["status"] == "Indexed" and doc["name"].lower().endswith(".pdf"):
            path = UPLOAD_DIR / doc["stored_name"]
            with path.open("rb") as source:
                hashes.add(hashlib.file_digest(source, "sha256").digest())
    return names, hashes


def run(folder: Path, *, apply=False, limit=None, only=None):
    if not folder.is_dir():
        raise ValueError("Expected a PDF directory")
    if (apply and limit is None) or (limit is not None and limit < 1):
        raise ValueError("Specify a positive --limit for imports")

    names, hashes = inventory()
    paths = folder.rglob("*")
    if only:
        if any(Path(name).name != name for name in only):
            raise ValueError("--only accepts filenames in the supplied directory")
        paths = [folder / name for name in set(only)]
    files = sorted(
        path for path in paths
        if path.suffix.lower() == ".pdf" and path.is_file() and not path.is_symlink()
        and not path.resolve().is_relative_to(UPLOAD_DIR.resolve())
    )
    if only and len(files) != len(set(only)):
        raise ValueError("Every --only filename must be an existing source PDF")
    counts = Counter()
    attempts = 0
    print("APPLY" if apply else "DRY RUN", f"| {len(files)} PDFs found")
    for number, path in enumerate(files, 1):
        if attempts == limit:
            break
        label = f"[{number}/{len(files)}] {path.relative_to(folder)}"
        try:
            with path.open("rb") as source:
                content = source.read(MAX_FILE_SIZE + 1)
            if not content or len(content) > MAX_FILE_SIZE:
                raise ValueError("Empty file or exceeds 25 MB")
            if b"%PDF-" not in content[:1024]:
                raise ValueError("Missing PDF header")
            digest = hashlib.sha256(content).digest()
            name = path.name.casefold()
            if digest in hashes:
                status = "duplicate"
            elif name in names:
                status = "conflict"
            else:
                attempts += 1
                if apply:
                    print(label, "indexing", flush=True)
                    store_document(path.name, content)
                hashes.add(digest)
                names.add(name)
                status = "indexed" if apply else "planned"
            counts[status] += 1
            print(label, status)
        except Exception as exc:
            counts["failed"] += 1
            # Database diagnostics can contain text from a document. Log only
            # the error class, source location and SQLSTATE for those failures.
            detail = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            if getattr(exc, "sqlstate", None):
                detail += f" (SQLSTATE {exc.sqlstate})"
            print(label, "failed:", detail, flush=True)
    print("Summary", dict(counts), "unprocessed", len(files) - counts.total())
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--apply", action="store_true", help="Index new files (requires --limit)")
    parser.add_argument("--limit", type=int, help="Maximum new PDF attempts, excluding skips")
    parser.add_argument("--only", nargs="+", help="Restrict to these exact PDF filenames")
    args = parser.parse_args()
    try:
        counts = run(args.folder, apply=args.apply, limit=args.limit, only=args.only)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    return int(bool(counts["failed"] or counts["conflict"]))


if __name__ == "__main__":
    raise SystemExit(main())
