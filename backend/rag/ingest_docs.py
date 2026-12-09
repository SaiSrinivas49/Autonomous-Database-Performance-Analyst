
import json
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "knowledge_base" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

DOCUMENTATION_URLS = [
    "https://www.postgresql.org/docs/18/using-explain.html",
    "https://www.postgresql.org/docs/18/planner-stats.html",
    "https://www.postgresql.org/docs/18/indexes.html",
    "https://www.postgresql.org/docs/18/indexes-examine.html",
    "https://www.postgresql.org/docs/18/routine-vacuuming.html",
    "https://www.postgresql.org/docs/18/sql-analyze.html",
    "https://www.postgresql.org/docs/18/sql-vacuum.html",
]

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200


def download_document(url):
    response = requests.get(url, timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    content = soup.select_one("#docContent") or soup.find("main")
    if content is None:
        raise ValueError(f"Could not find documentation content: {url}")

    title = content.find("h1")
    title = title.get_text(" ", strip=True) if title else url

    # Remove elements that are not part of the documentation text.
    for element in content.select("script, style, nav, .navheader, .navfooter"):
        element.decompose()

    text = content.get_text(separator="\n", strip=True)
    text = re.sub(r"\n{2,}", "\n\n", text)

    return {
        "title": title,
        "url": url,
        "text": text,
    }


def chunk_document(document):
    text = document["text"]
    chunks = []

    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        chunk_text = text[start:end].strip()

        if chunk_text:
            chunks.append({
                "text": chunk_text,
                "title": document["title"],
                "source": document["url"],
                "chunk_index": len(chunks),
            })

        if end == len(text):
            break

        start = end - CHUNK_OVERLAP

    return chunks


def main():
    all_chunks = []

    for url in DOCUMENTATION_URLS:
        print(f"Downloading: {url}")

        try:
            document = download_document(url)
            chunks = chunk_document(document)
            all_chunks.extend(chunks)

            filename = re.sub(
                r"[^a-zA-Z0-9_-]", "_", document["title"]
            ) + ".txt"

            (RAW_DIR / filename).write_text(
                document["text"], encoding="utf-8"
            )

            print(f"  Extracted {len(chunks)} chunks")

        except Exception as error:
            print(f"  Failed: {error}")

    output_file = RAW_DIR / "document_chunks.json"
    output_file.write_text(
        json.dumps(all_chunks, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nDocumentation ingestion completed.")
    print(f"Total chunks: {len(all_chunks)}")
    print(f"Saved to: {output_file}")


if __name__ == "__main__":
    main()
