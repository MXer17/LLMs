"""Local PDF conversion for text-based reports. Keep the models warm across files."""

from functools import lru_cache
from pathlib import Path
from threading import Lock

from app.services.financial_tables import format_table


_conversion_lock = Lock()


@lru_cache(maxsize=1)
def _converter():
    # Avoid loading PyTorch in chat-only processes and dry runs.
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions(
        do_ocr=False,
        do_table_structure=True,
        accelerator_options=AcceleratorOptions(device=AcceleratorDevice.AUTO, num_threads=4),
    )
    return DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)},
    )


def convert_pdf(path: Path, *, page_range=None):
    kwargs = {} if page_range is None else {"page_range": page_range}
    with _conversion_lock:
        result = _converter().convert(path, **kwargs)
    if result.status.value != "success":
        raise ValueError(f"Incomplete PDF conversion: {result.status.value}")
    return result.document


def _clean(text):
    return " ".join(text.replace("\x00", " ").split())


def _table_parts(table):
    rows = [[_clean(cell.text) for cell in row] for row in table.data.grid]
    if not rows or not rows[0]:
        return None
    annual = format_table(rows)
    if annual:
        return annual

    # Keep Docling's cell positions, including blanks, for other table layouts.
    lines = ["| " + " | ".join(row) + " |" for row in rows]
    divider = "| " + " | ".join(["---"] * len(rows[0])) + " |"
    return lines[0] + "\n" + divider, lines[1:]


def document_pages(document):
    """Build the page and table spans used by the existing chunker."""
    pages = {}
    for item, _ in document.iterate_items():
        if not item.prov:
            continue
        number = item.prov[0].page_no
        is_table = item.label == "table"
        table = _table_parts(item) if is_table else None
        text = "\n".join([table[0], *table[1]]) if table else _clean(getattr(item, "text", ""))
        if not text:
            continue
        page = pages.setdefault(number, {"page": number, "text": "", "tables": []})
        if page["text"]:
            page["text"] += "\n"
        start = len(page["text"])
        page["text"] += text
        if table:
            page["tables"].append({
                "start": start, "end": len(page["text"]), "header": table[0], "rows": table[1],
            })
    return [pages[number] for number in sorted(pages)]
