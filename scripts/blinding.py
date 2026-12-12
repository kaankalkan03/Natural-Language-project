"""Which route is shown as A and which as B.

Each mapping has its own secret salt and stays in private/ (ignored by Git)
until the judgments that use it are recorded. eval/mapping_sha256.json is
committed before the first judgment and proves that the mapping was not changed.
"""

import json
import secrets

from common import FROZEN, ROOT, read_ids, sha256_file, sha256_text, write_json

JUDGE_ITEMS = 300
NAMES = ("judge", "bilingual_form", "turkish_form")
PRIVATE = ROOT / "private"
PUBLISHED = ROOT / "eval"
HASHES = PUBLISHED / "mapping_sha256.json"


def judge_items():
    return read_ids(FROZEN / "judge_order.ids")[:JUDGE_ITEMS]


def draw(salt, item_id, purpose):
    """True if the direct translation is shown as A."""
    return int(sha256_text(f"{salt}|{purpose}|{item_id}"), 16) % 2 == 0


def make_mapping(name, items, salt):
    mapping = {"name": name, "salt": salt, "direct_is_A": {i: draw(salt, i, "main") for i in items}}
    if name == "judge":
        mapping["direct_is_A_round3"] = {i: draw(salt, i, "round3") for i in items}
    return mapping


def create():
    if HASHES.exists():
        raise SystemExit(f"{HASHES.name} exists: the mappings are already fixed")
    for name in NAMES:
        write_json(PRIVATE / f"mapping_{name}.json", make_mapping(name, judge_items(), secrets.token_hex(32)))
    write_json(HASHES, {name: sha256_file(PRIVATE / f"mapping_{name}.json") for name in NAMES})


def load(name):
    """The mapping, after checking it against the committed hash."""
    path = next((p for p in (PRIVATE / f"mapping_{name}.json", PUBLISHED / f"mapping_{name}.json") if p.exists()), None)
    if path is None:
        raise SystemExit(f"mapping_{name}.json not found")
    if sha256_file(path) != json.loads(HASHES.read_text(encoding="utf-8"))[name]:
        raise SystemExit(f"{path.name} does not match {HASHES.name}")
    return json.loads(path.read_text(encoding="utf-8"))


def publish(name):
    """Copy a mapping into eval/ once its judgments are complete."""
    write_json(PUBLISHED / f"mapping_{name}.json", load(name))


def sides(mapping, item_id, round_number=1):
    """The routes shown as (A, B). Round 2 swaps round 1; round 3 has its own draw."""
    key = "direct_is_A_round3" if round_number == 3 else "direct_is_A"
    direct_first = mapping[key][item_id] != (round_number == 2)
    return ("direct", "pivot") if direct_first else ("pivot", "direct")


def canonical(verdict, shown):
    """Translate an answer (A, B, tie, review) into direct, pivot, tie or review."""
    return {"A": shown[0], "B": shown[1]}.get(verdict, verdict)
