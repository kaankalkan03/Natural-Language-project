"""Download FLORES+ devtest for Kurmanji, Turkish and English.

    HF_TOKEN=... python scripts/fetch_flores.py

FLORES+ is gated: accept its terms on Hugging Face first. Its card asks users
not to redistribute the text publicly, so the sentences go to private/ (never
committed) and the repository keeps only IDs, article data and SHA-256 values.
"""

import json
import os

from common import ROOT, sha256_text, write_jsonl

DATASET = "openlanguagedata/flores_plus"
REVISION = "286d1e920e5ad8cf3a5bbbb5baac111d13d082de"
LANGUAGES = {"kmr": "kmr_Latn", "tur": "tur_Latn", "eng": "eng_Latn"}
TEXT = ROOT / "private" / "flores_devtest.jsonl"
INDEX = ROOT / "data" / "flores_plus" / "devtest_index.jsonl"


def join(files):
    """Join the three language files by sentence id."""
    if len({frozenset(rows) for rows in files.values()}) != 1:
        raise SystemExit("the language files do not have the same sentence ids")
    text, index = [], []
    for number in sorted(files["kmr"]):
        rows = {key: files[key][number] for key in LANGUAGES}
        url = rows["eng"].get("url") or rows["kmr"].get("url")
        if not url:
            raise SystemExit(f"no article url; columns: {sorted(rows['eng'])}")
        item = {"item_id": f"flores-{number:04d}", "doc_id": url}
        text.append(item | {key: rows[key]["text"] for key in LANGUAGES} | {"flags": []})
        index.append(item | {"domain": rows["eng"].get("domain"), "topic": rows["eng"].get("topic")}
                     | {f"sha256_{key}": sha256_text(rows[key]["text"]) for key in LANGUAGES})
    return text, index


def main():
    from huggingface_hub import hf_hub_download

    files = {}
    for key, code in LANGUAGES.items():
        path = hf_hub_download(DATASET, f"devtest/{code}.jsonl", repo_type="dataset",
                               revision=REVISION, token=os.environ.get("HF_TOKEN"))
        with open(path, encoding="utf-8") as lines:
            files[key] = {int(row["id"]): row for row in map(json.loads, lines)}
    text, index = join(files)
    write_jsonl(TEXT, text)
    write_jsonl(INDEX, index)
    print(f"{len(text)} sentences from {len({row['doc_id'] for row in text})} articles")


if __name__ == "__main__":
    main()
