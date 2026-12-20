"""Conservative extraction of ruled financial tables with distinct year columns."""

import logging
import re


logger = logging.getLogger(__name__)
YEAR = re.compile(r"(?:19|20)\d{2}")
YEAR_PAIR = re.compile(r"\b(?:19|20)\d{2}\s+(?:19|20)\d{2}\b")


def _markdown(cells):
    return "| " + " | ".join(cell.replace("|", r"\|") for cell in cells) + " |"


def format_table(rows):
    """Return a repeatable header and whole rows, or None for uncertain layouts."""
    for index, row in enumerate(rows[:3]):
        columns = [i for i, cell in enumerate(row) if i and YEAR.fullmatch(cell)]
        if len(columns) >= 2:
            break
    else:
        return None

    years = [row[i] for i in columns]
    if len(set(years)) != len(years):
        return None  # Multiple measures grouped under different spanning headers.
    if any(cell for i, cell in enumerate(row) if i and i not in columns):
        return None

    heading = [" ".join(filter(None, line)) for line in rows[:index]]
    heading.append(_markdown([row[0], *years]))
    heading.append(_markdown(["---"] * (len(years) + 1)))
    body = []
    for line in rows[index + 1:]:
        if not any(line):
            continue
        if not line[0] or any(line[columns[-1] + 1:]):
            return None
        cells = [line[0]]
        previous = 0
        for col in columns:
            # Some filings put the currency symbol in a separate spacer cell.
            spacer = "".join(line[previous + 1:col])
            if spacer not in ("", "$"):
                return None
            cells.append((spacer + " " + line[col]).strip())
            previous = col
        body.append(_markdown(cells))
    if body:
        return "\n".join(heading), body


def find_annual_tables(page, text):
    """Locate exact spans in the original text so prose isn't lost or duplicated."""
    if not YEAR_PAIR.search(text):
        return []
    try:
        tables = page.find_tables(strategy="lines").tables
        if not tables:
            return []
        positions = [i for i, char in enumerate(text) if not char.isspace()]
        compact = "".join(text[i] for i in positions)
        matches = []
        for table in tables:
            rows = [[" ".join((cell or "").split()) for cell in row] for row in table.extract()]
            formatted = format_table(rows)
            if not formatted:
                continue
            content = "".join(cell.replace(" ", "") for row in rows for cell in row)
            start = compact.find(content)
            if start < 0 or compact.find(content, start + 1) >= 0:
                continue
            end = positions[start + len(content) - 1] + 1
            if matches and positions[start] < matches[-1]["end"]:
                continue
            header, body = formatted
            matches.append({"start": positions[start], "end": end, "header": header, "rows": body})
        return matches
    except Exception:
        # Optional layout analysis must not prevent indexing a readable PDF.
        logger.warning("Table extraction failed on PDF page %s", page.number + 1, exc_info=True)
        return []


def table_chunks(table, chunk_size):
    """Repeat the header instead of overlapping partial rows."""
    header = table["header"]
    parts = []
    current = header
    for row in table["rows"]:
        if len(header) + 1 + len(row) > chunk_size:
            return []  # Caller uses the original text splitter for this table.
        if len(current) + 1 + len(row) > chunk_size:
            parts.append(current)
            current = header
        current += "\n" + row
    parts.append(current)
    return parts
