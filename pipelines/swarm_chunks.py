"""Split content/questions.json into fixed chunks for the Haiku content swarm.

Issue #4 part 4a: the translation/explanation work is farmed out to ~30
parallel Haiku sub-agents (one per chunk x language). This module owns the
*chunking* half — deterministic and re-runnable, so a chunk's membership never
shifts between swarm waves (important once workers start filling in chunks
incrementally: pipelines/merge_swarm.py trusts these files as the source of
truth for "which 46 questions does chunk N own").

Ordering (stable across runs as long as questions.json is unchanged):
  1. scope "general", by catalog_number ascending (1..300)
  2. Bundesland scopes, alphabetically by code, by catalog_number ascending
     (1..10 each)

460 questions / 10 chunks = 46 questions per chunk, taken as contiguous slices
over that sorted list. Chunk boundaries do not line up with scope boundaries
(chunk 7 straddles the general/state boundary) — that's fine, chunk membership
is tracked per chunk file, not per scope.

Run:

    python -m pipelines.swarm_chunks
"""

from __future__ import annotations

import json
from pathlib import Path

from pipelines.bundesland import scope_sort_key

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_PATH = ROOT / "content" / "questions.json"
CHUNKS_DIR = ROOT / ".superpowers" / "sdd" / "swarm" / "inputs"

CHUNK_COUNT = 10
CHUNK_SIZE = 46

# The fields a chunk worker needs: the German source + enough to reference the
# question unambiguously. `correct_text` is included so translators/explainers
# don't have to cross-reference `options[correct_index]` themselves.
_CHUNK_FIELDS = ("scope", "catalog_number", "text_de", "options", "correct_index", "topic")


def load_sorted_questions(questions_path: Path = QUESTIONS_PATH) -> list[dict]:
    catalog = json.loads(questions_path.read_text(encoding="utf-8"))
    questions = catalog["questions"]
    return sorted(questions, key=lambda q: (scope_sort_key(q["scope"]), q["catalog_number"]))


def build_chunks(questions: list[dict]) -> list[list[dict]]:
    expected = CHUNK_COUNT * CHUNK_SIZE
    if len(questions) != expected:
        raise SystemExit(
            f"expected {expected} questions ({CHUNK_COUNT} x {CHUNK_SIZE}), found "
            f"{len(questions)} — chunk count/size no longer divide the catalog evenly, "
            "update pipelines/swarm_chunks.py"
        )
    chunks: list[list[dict]] = []
    for i in range(CHUNK_COUNT):
        start = i * CHUNK_SIZE
        records = []
        for q in questions[start : start + CHUNK_SIZE]:
            record = {field: q[field] for field in _CHUNK_FIELDS}
            record["correct_text"] = q["options"][q["correct_index"]]
            records.append(record)
        chunks.append(records)
    return chunks


def write_chunks(chunks: list[list[dict]], out_dir: Path = CHUNKS_DIR) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, chunk in enumerate(chunks, start=1):
        path = out_dir / f"chunk_{i:02d}.json"
        path.write_text(json.dumps(chunk, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def main() -> None:
    questions = load_sorted_questions()
    chunks = build_chunks(questions)
    paths = write_chunks(chunks)
    print(
        f"wrote {len(paths)} chunk files ({CHUNK_SIZE} questions each, "
        f"{sum(len(c) for c in chunks)} total) to {CHUNKS_DIR.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
