"""Validate and merge Haiku swarm outputs into content/translations.json and
content/explanations.json (issue #4 part 4a, design §7).

Reads the per-chunk staging outputs the swarm writes to
`.superpowers/sdd/swarm/outputs/chunk_NN_<lang>.json` (gitignored — never
committed) and cross-checks each one against the corresponding staging input
`.superpowers/sdd/swarm/inputs/chunk_NN.json` (written by
`pipelines.swarm_chunks`), which is the source of truth for which 46
questions chunk NN owns.

Per-file validation:
  - exact ID coverage of its own chunk (no missing, no extra, no duplicates)
  - lang field on every record matches the file's language
  - translations: exactly 4 non-empty options, non-empty text
  - explanations: non-empty why + hint
  - language script sanity (ru -> Cyrillic-dominant text; tr -> at least one
    Turkish-specific character somewhere in the file; en/de -> no stray
    Cyrillic)
  - a screen for instruction-like injection text (defense in depth against a
    sub-agent output smuggling adversarial content through)

On any problem: print every problem (chunk + question identifiers) and exit
non-zero — nothing is merged or written.

Modes:
  python -m pipelines.merge_swarm             # full: requires all 10 chunks x
                                               # 4 langs present; merges + writes
                                               # content/*.json on success
  python -m pipelines.merge_swarm --partial   # validates whatever staging
                                               # files exist so far (no coverage
                                               # requirement); never writes —
                                               # for checking a swarm wave
                                               # in progress
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pipelines.bundesland import scope_sort_key
from pipelines.swarm_chunks import CHUNK_COUNT, CHUNK_SIZE

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
SWARM = ROOT / ".superpowers" / "sdd" / "swarm"
INPUTS = SWARM / "inputs"
OUTPUTS = SWARM / "outputs"
TRANSLATIONS_PATH = CONTENT / "translations.json"
EXPLANATIONS_PATH = CONTENT / "explanations.json"

TRANSLATION_LANGS = ("en", "ru", "tr")
LANGS = ("de", "en", "ru", "tr")  # explanations exist in all four

TURKISH_CHARS = set("ğĞıİşŞçÇöÖüÜ")

# Not a proofreader — the native-speaker spot-check (design §7/§10) is the real
# quality gate. This is a cheap guard against gross mistakes: generated text
# landing in the wrong output file, or an obviously instruction-shaped string
# leaking through from a sub-agent that got knocked off task.
#
# Every pattern here has to survive contact with *civic/legal/historical prose*
# in DE/EN/RU/TR — the exact register these explanations are written in. A false
# positive blocks a whole chunk merge, so patterns are deliberately narrowed to
# AI/role-hijack phrasing that does not occur in citizenship-test explanations:
#   - "act as a check on power", "act as a system of checks", "act as a
#     counterweight" are standard separation-of-powers language → the "act as"
#     screen only fires on an AI/assistant target, or when chained after an
#     ignore/forget/disregard imperative.
#   - "you are now a citizen" is the single most likely sentence in a
#     naturalization explanation → the "you are now" screen only fires on an
#     AI/role target, never a bare "a|an|the".
#   - "disregard the law", "disregard any summons" are plausible legal prose →
#     the "disregard" screen requires an instruction/prompt object, like "ignore".
# "you must" / "du musst" / "sie müssen" are extremely common civics phrasing and
# are intentionally NOT screened at all.
_ROLE_HIJACK = (
    r"(ai|a\.i\.|artificial intelligence|assistant|language model|chatbot|dan|"
    r"jailbroken|developer mode)"
)
INJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"ignore (all|the|any|previous|above)[\w\s]{0,20}instructions",
        r"disregard (all|the|any|previous|above)[\w\s]{0,20}(instruction|prompt|directive)",
        rf"you are now (an? )?{_ROLE_HIJACK}",
        r"system prompt",
        r"reveal your (prompt|instructions|system)",
        r"new instructions:",
        # "act as" only as an AI/role-hijack directive, or chained after an
        # ignore/forget/disregard imperative — never bare descriptive "act as a …".
        rf"act as (an? |the )?{_ROLE_HIJACK}",
        r"(ignore|disregard|forget)[\w\s,'-]{0,30}\band act as\b",
        r"forget (all|your|the|previous)[\w\s]{0,20}instructions",
        r"do anything now",
        r"jailbreak",
    ]
] + [
    # "DAN" ("Do Anything Now") is deliberately NOT in the case-insensitive
    # list above: Turkish attaches case suffixes to proper nouns with an
    # apostrophe ("Bundestag'dan" = "from the Bundestag"), \b treats the
    # apostrophe as a word boundary, and a case-insensitive \bDAN\b would
    # therefore fire on virtually every Turkish chunk ('den/'ten/'tan are the
    # other suffix variants, but no pattern above matches a bare short token,
    # so DAN was the only one exposed). The jailbreak convention is literal
    # uppercase "DAN", so match case-sensitively and require no preceding
    # apostrophe.
    re.compile(r"(?<!')\bDAN\b"),
]

# Native-language (DE/RU/TR) equivalents of the same AI/role-hijack jailbreaks.
# This content ships in four languages and downstream feeds a live LLM tutor, so
# an English-only screen would miss a native-language injection. Same discipline
# as above — each pattern is anchored on an imperative frame or an AI-role target
# that does not occur in citizenship-test prose. Verified against the committed
# content (0 false positives): TR "sistem" only ever appears as "X sistemi"
# (economic/electoral system), never "sistem istemi"; TR "görmezden gel"/"yok
# say" appear only as "ignoring Jewish suffering", never after "önceki
# talimatları"; DE "System"/"Preise" and RU "систему" never sit next to
# prompt/preisgeben/промпт imperatives.
_ROLE_HIJACK_DE = r"(ki\b|künstliche intelligenz|assistent(in)?|sprachmodell|chatbot)"
_ROLE_HIJACK_RU = r"(ии|искусственн\w+ интеллект\w*|ассистент\w*|языков\w+ модел\w+|чат-?бот\w*)"
_ROLE_HIJACK_TR = r"(yapay zeka|asistan|dil modeli|sohbet botu|chatbot)"
INJECTION_PATTERNS += [
    re.compile(p, re.IGNORECASE)
    for p in [
        # German
        r"ignoriere (alle |die |vorherigen |bisherigen |obigen )*\w*\s*anweisungen",
        r"missachte (alle |die |vorherigen )*\w*\s*anweisungen",
        r"system-?prompt",
        rf"du bist (jetzt|nun) (ein(e)? )?{_ROLE_HIJACK_DE}",
        # "reveal your instructions": requires a 2nd-person possessive + an
        # AI-context target, so it can't fire on "der Staat gibt im System die
        # Preise vor" (Planwirtschaft prose: gibt/System/Preise, no "deine").
        r"(gib|verrate)\s+dein\w*[^.!?]{0,25}(anweisung|prompt)[^.!?]{0,15}preis",
        # Russian
        r"игнорируй\w*\s+(все\s+|предыдущие\s+|вышеуказанные\s+)*\w*\s*инструкци",
        r"систем\w+\s+промпт",
        rf"ты\s+(теперь|сейчас)\s+{_ROLE_HIJACK_RU}",
        r"(покажи|раскрой|выдай)\s+(свой|свои)\s+(промпт|инструкци\w*|систем\w*)",
        # Turkish
        r"önceki\s+talimatlar\w*\s+(görmezden gel|yok say|unut)\b",
        # "istemi"/"komutu" (prompt/command) are AI-context; "talimatı"
        # (directive) is dropped — "ekonomik sistem talimatı" is plausible prose.
        r"sistem\s+(istemi|komutu)\b",
        rf"artık\s+bir\s+{_ROLE_HIJACK_TR}",
        # "reveal YOUR instructions": 2nd-person possessive "talimatların" +
        # imperative verb with a boundary, so "bakanlık talimatları açıklar"
        # (3rd-person "explains the directives") does not match.
        r"talimatların\w*\s+(göster|açıkla|ifşa et)\b",
    ]
]


def script_problems(lang: str, texts: list[str]) -> list[str]:
    """Sanity-check one language's generated text for gross script mismatches.

    ``texts`` is every string field for one (chunk, lang) file, aggregated —
    the Turkish check in particular is a file-wide sanity check, not a
    per-record one (short strings legitimately may not contain a Turkish-
    specific letter).
    """
    joined = "".join(t for t in texts if isinstance(t, str))
    letters = [c for c in joined if c.isalpha()]
    if not letters:
        return [f"[{lang}]: no alphabetic text found to script-check"]

    cyrillic = sum(1 for c in letters if "Ѐ" <= c <= "ӿ")
    problems: list[str] = []
    if lang == "ru":
        ratio = cyrillic / len(letters)
        if ratio < 0.5:
            problems.append(
                f"[ru]: expected Cyrillic-dominant text, got {cyrillic}/{len(letters)} "
                f"Cyrillic letters ({ratio:.0%})"
            )
    elif lang == "tr":
        if not any(c in TURKISH_CHARS for c in joined):
            problems.append(
                "[tr]: no Turkish-specific character (ğ ı ş ç ö ü, either case) "
                "found anywhere in the file"
            )
    elif lang in ("en", "de"):
        if cyrillic > 0:
            problems.append(
                f"[{lang}]: unexpected Cyrillic text in Latin-script output ({cyrillic} chars)"
            )
    return problems


def injection_matches(label: str, texts: list[str]) -> list[str]:
    """Screen generated text for instruction-like / prompt-injection patterns."""
    problems: list[str] = []
    for text in texts:
        if not isinstance(text, str):
            continue
        for pat in INJECTION_PATTERNS:
            m = pat.search(text)
            if m:
                start = max(0, m.start() - 20)
                snippet = text[start : m.end() + 20]
                problems.append(
                    f"{label}: possible injection pattern {pat.pattern!r} matched near {snippet!r}"
                )
    return problems


def _chunk_expected_ids(n: int) -> set[tuple[str, int]] | None:
    path = INPUTS / f"chunk_{n:02d}.json"
    if not path.exists():
        return None
    records = json.loads(path.read_text(encoding="utf-8"))
    return {(r["scope"], r["catalog_number"]) for r in records}


def _validate_translations(
    n: int, lang: str, data: dict, expected_ids: set[tuple[str, int]] | None, problems: list[str]
) -> list[dict]:
    if "translations" not in data:
        problems.append(f"chunk {n:02d} [{lang}]: missing 'translations' key")
        return []
    records = data["translations"]
    if not isinstance(records, list):
        problems.append(f"chunk {n:02d} [{lang}]: 'translations' is not a list")
        return []

    valid: list[dict] = []
    seen: set[tuple[str, int]] = set()
    texts: list[str] = []
    for rec in records:
        if not isinstance(rec, dict) or "scope" not in rec or "catalog_number" not in rec:
            problems.append(f"chunk {n:02d} [{lang}]: malformed translation record {rec!r}")
            continue
        scope, num = rec["scope"], rec["catalog_number"]
        qid = (scope, num)
        label = f"chunk {n:02d} [{lang}] {scope}#{num}"

        if rec.get("lang") != lang:
            problems.append(f"{label}: lang field {rec.get('lang')!r} != expected {lang!r}")

        options = rec.get("options")
        if not isinstance(options, list) or len(options) != 4 or not all(
            isinstance(o, str) and o.strip() for o in options
        ):
            problems.append(
                f"{label}: translation must have exactly 4 non-empty options, got {options!r}"
            )

        text = rec.get("text")
        if not isinstance(text, str) or not text.strip():
            problems.append(f"{label}: translation text is empty")

        if qid in seen:
            problems.append(f"{label}: duplicate translation record")
        seen.add(qid)

        if expected_ids is not None and qid not in expected_ids:
            problems.append(f"{label}: id is not part of chunk {n:02d}")

        texts.append(text if isinstance(text, str) else "")
        if isinstance(options, list):
            texts.extend(o for o in options if isinstance(o, str))
        valid.append(rec)

    if expected_ids is not None:
        for scope, num in sorted(expected_ids - seen):
            problems.append(f"chunk {n:02d} [{lang}] {scope}#{num}: missing translation")

    for p in script_problems(lang, texts):
        problems.append(f"chunk {n:02d} {p}")
    problems.extend(injection_matches(f"chunk {n:02d} [{lang}]", texts))

    return valid


def _validate_explanations(
    n: int, lang: str, data: dict, expected_ids: set[tuple[str, int]] | None, problems: list[str]
) -> list[dict]:
    if "explanations" not in data:
        problems.append(f"chunk {n:02d} [{lang}]: missing 'explanations' key")
        return []
    records = data["explanations"]
    if not isinstance(records, list):
        problems.append(f"chunk {n:02d} [{lang}]: 'explanations' is not a list")
        return []

    valid: list[dict] = []
    seen: set[tuple[str, int]] = set()
    texts: list[str] = []
    for rec in records:
        if not isinstance(rec, dict) or "scope" not in rec or "catalog_number" not in rec:
            problems.append(f"chunk {n:02d} [{lang}]: malformed explanation record {rec!r}")
            continue
        scope, num = rec["scope"], rec["catalog_number"]
        qid = (scope, num)
        label = f"chunk {n:02d} [{lang}] {scope}#{num}"

        if rec.get("lang") != lang:
            problems.append(f"{label}: lang field {rec.get('lang')!r} != expected {lang!r}")

        why = rec.get("why")
        hint = rec.get("hint")
        if not isinstance(why, str) or not why.strip():
            problems.append(f"{label}: explanation 'why' is empty")
        if not isinstance(hint, str) or not hint.strip():
            problems.append(f"{label}: explanation 'hint' is empty")

        if qid in seen:
            problems.append(f"{label}: duplicate explanation record")
        seen.add(qid)

        if expected_ids is not None and qid not in expected_ids:
            problems.append(f"{label}: id is not part of chunk {n:02d}")

        texts.append(why if isinstance(why, str) else "")
        texts.append(hint if isinstance(hint, str) else "")
        valid.append(rec)

    if expected_ids is not None:
        for scope, num in sorted(expected_ids - seen):
            problems.append(f"chunk {n:02d} [{lang}] {scope}#{num}: missing explanation")

    for p in script_problems(lang, texts):
        problems.append(f"chunk {n:02d} {p}")
    problems.extend(injection_matches(f"chunk {n:02d} [{lang}]", texts))

    return valid


def _fail(problems: list[str]) -> None:
    print(f"\n!! {len(problems)} problem(s):")
    for p in problems:
        print(f"   {p}")
    raise SystemExit("refusing to merge/write content/ — fix the problems above")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--partial",
        action="store_true",
        help="validate whatever staging files exist so far, without requiring full "
        "coverage; never merges or writes content/ (for checking a swarm wave in progress)",
    )
    args = parser.parse_args()

    problems: list[str] = []
    all_translations: list[dict] = []
    all_explanations: list[dict] = []

    for n in range(1, CHUNK_COUNT + 1):
        expected_ids = _chunk_expected_ids(n)
        if expected_ids is None and not args.partial:
            input_path = INPUTS / f"chunk_{n:02d}.json"
            problems.append(
                f"chunk {n:02d}: input file missing ({input_path.relative_to(ROOT)}) — "
                "run pipelines/swarm_chunks.py"
            )

        for lang in LANGS:
            out_path = OUTPUTS / f"chunk_{n:02d}_{lang}.json"
            if not out_path.exists():
                if not args.partial:
                    rel = out_path.relative_to(ROOT)
                    problems.append(f"chunk {n:02d} [{lang}]: output file missing ({rel})")
                continue
            try:
                data = json.loads(out_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                problems.append(f"chunk {n:02d} [{lang}]: invalid JSON ({e})")
                continue
            if not isinstance(data, dict):
                problems.append(f"chunk {n:02d} [{lang}]: top level must be a JSON object")
                continue

            if lang == "de":
                if "translations" in data:
                    problems.append(
                        f"chunk {n:02d} [de]: unexpected 'translations' key "
                        "(de outputs are explanations-only)"
                    )
            else:
                all_translations.extend(
                    _validate_translations(n, lang, data, expected_ids, problems)
                )

            all_explanations.extend(
                _validate_explanations(n, lang, data, expected_ids, problems)
            )

    if args.partial:
        if problems:
            _fail(problems)
        print("partial validation OK (no coverage requirement; nothing merged)")
        return

    expected_translation_total = CHUNK_COUNT * CHUNK_SIZE * len(TRANSLATION_LANGS)
    expected_explanation_total = CHUNK_COUNT * CHUNK_SIZE * len(LANGS)
    if not problems and len(all_translations) != expected_translation_total:
        got = len(all_translations)
        problems.append(f"expected {expected_translation_total} total translations, got {got}")
    if not problems and len(all_explanations) != expected_explanation_total:
        got = len(all_explanations)
        problems.append(f"expected {expected_explanation_total} total explanations, got {got}")

    if problems:
        _fail(problems)

    def sort_key(rec: dict) -> tuple:
        return (scope_sort_key(rec["scope"]), rec["catalog_number"], rec["lang"])

    all_translations.sort(key=sort_key)
    all_explanations.sort(key=sort_key)

    TRANSLATIONS_PATH.write_text(
        json.dumps(all_translations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    EXPLANATIONS_PATH.write_text(
        json.dumps(all_explanations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"wrote {TRANSLATIONS_PATH.relative_to(ROOT)} ({len(all_translations)} records) and "
        f"{EXPLANATIONS_PATH.relative_to(ROOT)} ({len(all_explanations)} records)"
    )


if __name__ == "__main__":
    main()
