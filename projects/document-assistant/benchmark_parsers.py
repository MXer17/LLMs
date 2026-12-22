"""Read-only benchmark for three complete local FinanceBench reports."""

import argparse
import os
from pathlib import Path
from statistics import mean
import subprocess
import threading
import time

from app.services.docling_pdf import convert_pdf, document_pages
from app.services.document_processor import chunk_pages, extract_pdf_text
from app.services.financial_tables import find_annual_tables


CASES = [
    (2016, 16, "2016 | 2015", "Net sales | $ 30,109 | $ 30,274"),
    (2018, 58, "2018 | 2017", "net | 8,738 | 8,866"),
    (2018, 60, "2018 | 2017", "(PP&E) | (1,577) | (1,373)"),
    (2019, 46, "2019 | 2018", "(PP&E) | $ (1,699) | $ (1,577)"),
    (2019, 58, "2019 | 2018", "net | 9,333 | 8,738"),
]


def legacy_pages(path, number=None):
    import pymupdf

    pages = []
    with pymupdf.open(path) as pdf:
        for page in pdf if number is None else [pdf[number - 1]]:
            text = page.get_text().replace("\x00", " ").strip()
            if text:
                pages.append({"page": page.number + 1, "text": text,
                              "tables": find_annual_tables(page, text)})
    return pages


def check_rows(year, chunks):
    checks = {}
    for filing, number, years, row in CASES:
        if year != filing:
            continue
        hits = [c["text"] for c in chunks if c["metadata"]["page"] == number and row in c["text"]]
        checks[number] = (len(hits) == 1 and years in hits[0].replace("December 31, ", "")
                          and "millions" in hits[0].lower())
    return checks


def sample_gpu(stop, samples):
    while not stop.is_set():
        try:
            output = subprocess.check_output([
                "nvidia-smi", "-i", "0", "--query-gpu=utilization.gpu,memory.used",
                "--format=csv,noheader,nounits",
            ], text=True, timeout=5)
            samples.append(tuple(map(int, output.strip().split(","))))
        except (OSError, ValueError, subprocess.SubprocessError):
            return
        stop.wait(1)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parser", choices=["docling", "pymupdf"])
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    warmup = args.folder / "3M_2018_10K.pdf"
    if args.parser == "docling":
        document_pages(convert_pdf(warmup, page_range=(58, 58)))
        extract = extract_pdf_text
    else:
        legacy_pages(warmup, 58)
        extract = legacy_pages

    samples = []
    stop = threading.Event()
    monitor = threading.Thread(target=sample_gpu, args=(stop, samples), daemon=True)
    monitor.start()
    wall = cpu = pages_total = passed = 0
    for year in sorted({case[0] for case in CASES}):
        path = args.folder / f"3M_{year}_10K.pdf"
        start, cpu_start = time.perf_counter(), time.process_time()
        pages = extract(str(path))
        chunks = chunk_pages(pages, path.name)
        seconds = time.perf_counter() - start
        cpu_seconds = time.process_time() - cpu_start
        wall += seconds
        cpu += cpu_seconds
        pages_total += len(pages)
        checks = check_rows(year, chunks)
        passed += sum(checks.values())
        print(args.parser, year, f"{seconds:.2f}s, {cpu_seconds:.2f} CPU-s",
              len(pages), "pages", sum(len(p["tables"]) for p in pages), "tables",
              len(chunks), "chunks", checks, flush=True)
    stop.set()
    monitor.join()
    print(f"{wall:.2f}s, {pages_total / wall:.2f} nonempty pages/s, "
          f"process CPU {100 * cpu / wall / (os.cpu_count() or 1):.1f}%, "
          f"verified rows {passed}/{len(CASES)}")
    if samples:
        gpu, memory = zip(*samples)
        print(f"Device 0: {len(samples)} samples, GPU mean {mean(gpu):.1f}%, "
              f"peak {max(gpu)}%, peak memory {max(memory)} MiB")
    else:
        print("GPU metrics unavailable")
    return int(passed != len(CASES))


if __name__ == "__main__":
    raise SystemExit(main())
