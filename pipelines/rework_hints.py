"""Rework hints in content/explanations.json (issue #4 owner-review follow-up).

See docs/2026-07-08-hint-rework-design.md. Two independent, in-place edits —
translations.json, non-image `why` texts, and `de` non-image hints are never
touched:

  1. Image questions (43): overwrite `why` + `hint` in all four languages with
     a fixed per-language template. Removes the option-number bug (the option
     order can be shuffled, so "the answer is 4" is wrong) and any invented
     heraldry (the workers never saw the images).
  2. Non-image questions (417): overwrite the en/ru/tr `hint` with a layered,
     German-anchored hint produced by the Haiku hint swarm — the reviewed
     target-language meaning kept, plus a short German trigger -> answer anchor.

Subcommands:
    python -m pipelines.rework_hints chunks   # write swarm input files
    python -m pipelines.rework_hints merge    # validate + rewrite explanations.json
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pipelines.bundesland import scope_sort_key
from pipelines.merge_swarm import injection_matches, script_problems

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
QUESTIONS_PATH = CONTENT / "questions.json"
EXPLANATIONS_PATH = CONTENT / "explanations.json"
HINTS = ROOT / ".superpowers" / "sdd" / "hints"
INPUTS = HINTS / "inputs"
OUTPUTS = HINTS / "outputs"

# `de` non-image hints are already German and were not flagged — leaving them
# alone (surgical). The German anchor is only for translation readers.
HINT_LANGS = ("en", "ru", "tr")
CHUNK_COUNT = 5

# The marker every reworked non-image hint must carry (the German anchor).
ANCHOR_MARKER = "DE:"

# Signature of the image-question bug: a hint/why that pins the answer to a
# position. Bare nouns like "Nummer"/"position"/"номер" are NOT flagged (the
# template teaches "the position is no clue"); a standalone digit 1-4 or an
# ordinal ("fourth"/"vierte"/"dördüncü"/"четвёртый") IS.
IMAGE_NUMBER_REF = re.compile(
    r"\b[1-4]\b"
    r"|\b(erste|zweite|dritte|vierte)\b"
    r"|\b(first|second|third|fourth)\b"
    r"|\b(перв|втор|трет|четв[её]рт)\w*"
    r"|\b(birinci|ikinci|üçüncü|dördüncü)\b",
    re.IGNORECASE,
)

# Hand-authored German anchors that override the swarm's, applied to every
# language's hint for these questions (the anchor German is the same across
# en/ru/tr; only the meaning prefix differs and is kept). Two categories, per
# owner review 2026-07-09:
#   - negative / odd-one-out questions where a bare `category → answer` anchor
#     wrongly implies the answer belongs to the category — the negation is now
#     inside the anchor;
#   - weak-trigger anchors where the swarm used a generic word (Deutschland,
#     Staat, Recht) instead of the question's real keyword.
# Questions where the generic word IS the subject (e.g. "Deutschland ist …")
# are intentionally NOT overridden.
ANCHOR_OVERRIDES: dict[tuple[str, int], str] = {
    # 16 state "Welche Minister/Senator hat <state> nicht?" — answer is the
    # office the state does NOT have (foreign affairs is federal).
    ("BW", 10): "Baden-Württemberg hat keinen → Außenminister",
    ("BY", 10): "Bayern hat keinen → Außenminister",
    ("BB", 10): "Brandenburg hat keinen → Außenminister",
    ("BE", 10): "Berlin hat keinen → Senator für Außenbeziehungen",
    ("HB", 10): "Bremen hat keinen → Senator für Außenbeziehungen",
    ("HH", 10): "Hamburg hat keinen → Senator für Außenbeziehungen",
    ("HE", 10): "Hessen hat keinen → Außenminister",
    ("MV", 10): "Mecklenburg-Vorpommern hat keinen → Außenminister",
    ("NI", 10): "Niedersachsen hat keinen → Außenminister",
    ("NW", 10): "Nordrhein-Westfalen hat keinen → Außenminister",
    ("RP", 10): "Rheinland-Pfalz hat keinen → Außenminister",
    ("SL", 10): "Saarland hat keinen → Außenminister",
    ("SN", 10): "Sachsen hat keinen → Außenminister",
    ("ST", 10): "Sachsen-Anhalt hat keinen → Außenminister",
    ("SH", 10): "Schleswig-Holstein hat keinen → Außenminister",
    ("TH", 10): "Thüringen hat keinen → Außenminister",
    # odd-one-out generals — negation now inside the anchor.
    ("general", 8): "nicht im Grundgesetz → «alle gleich viel Geld»",
    ("general", 25): "kein Bundesland → Elsass-Lothringen",
    ("general", 30): "kein Merkmal der Demokratie → Pressezensur",
    ("general", 32): "keine staatliche Gewalt → Presse",
    ("general", 34): "Deutschland ist NICHT → eine Monarchie",
    ("general", 47): "nicht Staatsaufgabe → Urlaubsreisen bezahlen",
    ("general", 48): "kein Verfassungsorgan → die Bürgerversammlung",
    ("general", 54): "keine staatliche Gewalt → Direktive",
    ("general", 63): "nicht Exekutive → die Gerichte",
    ("general", 65): "nicht Aufgabe des Bundestags → das Bundeskabinett bilden",
    ("general", 100): "keine gesetzliche Sozialversicherung → Lebensversicherung",
    ("general", 159): "im Nationalsozialismus nicht → freie Wahlen",
    ("general", 168): "keine Besatzungsmacht → Japan",
    # weak-trigger generals — sharp content-word trigger.
    ("general", 3): "Rechtsstaat → auch der Staat muss Gesetze einhalten",
    ("general", 4): "Grundrecht → Meinungsfreiheit",
    ("general", 7): "Grundrecht → Glaubens- und Gewissensfreiheit",
    ("general", 28): "Bundestag wählen → das wahlberechtigte Volk",
    ("general", 35): "Sozialversicherung → Sozialabgaben",
    ("general", 42): "Gesetz beschließen → das Parlament",
    ("general", 43): "Partei verbieten → Kampf gegen die Verfassung",
    ("general", 46): "Staatsaufgabe → Straßen und Schulen bauen",
    ("general", 49): "Schulpolitik → die Bundesländer",
    ("general", 56): "Gemeindeverwaltung → Ordnungsamt",
    ("general", 58): "Minister ernennen → der Bundespräsident",
    ("general", 60): "Bundestag + Bundesrat → Legislative",
    ("general", 67): "Aufgabe der Bundesländer → Schulpolitik",
    ("general", 68): "Schulaufsicht → Aufgabe nach dem Grundgesetz",
    ("general", 75): "Staatsoberhaupt → Frank-Walter Steinmeier",
    ("general", 86): "Bundespräsident wählen → die Bundesversammlung",
}

# Fixed, honest replacement for every image question, per language. No digit,
# no ordinal, no invented visual detail — just "the order can change, memorize
# the image itself".
IMAGE_TEMPLATE = {
    "de": {
        "why": (
            "Dies ist eine Bildfrage: Unter mehreren Abbildungen müssen Sie die "
            "richtige erkennen. Die Reihenfolge der Bilder kann wechseln, deshalb "
            "hilft keine Merkregel über die Position — prägen Sie sich das "
            "richtige Bild selbst ein."
        ),
        "hint": (
            "Bildfrage — die Position ist keine Eselsbrücke; das richtige Bild "
            "einprägen."
        ),
    },
    "en": {
        "why": (
            "This is a picture question: you must recognize the correct image "
            "among several. Their order can change, so the position is no help — "
            "memorize the correct image itself."
        ),
        "hint": (
            "Picture question — the position is no clue; memorize the correct image."
        ),
    },
    "ru": {
        "why": (
            "Это вопрос с картинкой: среди нескольких изображений нужно узнать "
            "правильное. Порядок картинок может меняться, поэтому позиция не "
            "помогает — запомните само правильное изображение."
        ),
        "hint": (
            "Вопрос с картинкой — позиция не подсказка; запоминайте само "
            "изображение."
        ),
    },
    "tr": {
        "why": (
            "Bu bir görsel sorudur: birkaç görsel arasından doğru olanı tanımanız "
            "gerekir. Sıraları değişebilir, bu yüzden konum işe yaramaz — doğru "
            "görselin kendisini aklınızda tutun."
        ),
        "hint": (
            "Görsel soru — konum ipucu değildir; doğru görseli aklınızda tutun."
        ),
    },
}


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))["questions"]


def load_explanations() -> list[dict]:
    return json.loads(EXPLANATIONS_PATH.read_text(encoding="utf-8"))


def image_ids(questions: list[dict]) -> set[tuple[str, int]]:
    """Questions answered by picking an image: the options are the placeholder
    digits 1-4. A stem image with text answers is a normal question."""
    return {
        (q["scope"], q["catalog_number"])
        for q in questions
        if q.get("image") and q["options"] == ["1", "2", "3", "4"]
    }


def _slices(n: int, parts: int) -> list[tuple[int, int]]:
    """Split range(n) into `parts` near-equal contiguous [start, end) slices."""
    base, extra = divmod(n, parts)
    out, start = [], 0
    for i in range(parts):
        size = base + (1 if i < extra else 0)
        out.append((start, start + size))
        start += size
    return out


# --- chunks -----------------------------------------------------------------


def write_chunks() -> list[Path]:
    questions = load_questions()
    explanations = load_explanations()
    img = image_ids(questions)
    hint_by_key = {
        (e["scope"], e["catalog_number"], e["lang"]): e["hint"] for e in explanations
    }

    non_image = sorted(
        (q for q in questions if (q["scope"], q["catalog_number"]) not in img),
        key=lambda q: (scope_sort_key(q["scope"]), q["catalog_number"]),
    )

    INPUTS.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for idx, (start, end) in enumerate(_slices(len(non_image), CHUNK_COUNT), start=1):
        chunk_qs = non_image[start:end]
        for lang in HINT_LANGS:
            records = [
                {
                    "scope": q["scope"],
                    "catalog_number": q["catalog_number"],
                    "text_de": q["text_de"],
                    "options": q["options"],
                    "correct_text": q["options"][q["correct_index"]],
                    "current_hint": hint_by_key[(q["scope"], q["catalog_number"], lang)],
                }
                for q in chunk_qs
            ]
            path = INPUTS / f"chunk_{idx:02d}_{lang}.json"
            path.write_text(
                json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            paths.append(path)
    return paths


def cmd_chunks() -> None:
    paths = write_chunks()
    total = sum(len(json.loads(p.read_text(encoding="utf-8"))) for p in paths)
    print(
        f"wrote {len(paths)} hint-chunk input files "
        f"({CHUNK_COUNT} chunks x {len(HINT_LANGS)} langs, {total} records) "
        f"to {INPUTS.relative_to(ROOT)}"
    )


# --- merge ------------------------------------------------------------------


def _collect_swarm_hints(
    expected: set[tuple[str, int, str]], problems: list[str]
) -> dict[tuple[str, int, str], str]:
    """Read + validate every swarm output file into a {(scope,num,lang): hint} map."""
    hints: dict[tuple[str, int, str], str] = {}
    for idx in range(1, CHUNK_COUNT + 1):
        for lang in HINT_LANGS:
            path = OUTPUTS / f"chunk_{idx:02d}_{lang}.json"
            if not path.exists():
                problems.append(f"missing swarm output {path.relative_to(ROOT)}")
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                problems.append(f"{path.relative_to(ROOT)}: invalid JSON ({e})")
                continue
            records = data.get("hints") if isinstance(data, dict) else data
            if not isinstance(records, list):
                problems.append(f"{path.relative_to(ROOT)}: expected a 'hints' list")
                continue
            for rec in records:
                if not isinstance(rec, dict):
                    problems.append(f"{path.relative_to(ROOT)}: malformed record {rec!r}")
                    continue
                key = (rec.get("scope"), rec.get("catalog_number"), rec.get("lang"))
                label = f"{key[0]}#{key[1]} [{key[2]}]"
                if rec.get("lang") != lang:
                    problems.append(f"{label}: lang != file lang {lang!r}")
                hint = rec.get("hint")
                if not isinstance(hint, str) or not hint.strip():
                    problems.append(f"{label}: empty hint")
                    continue
                if ANCHOR_MARKER not in hint:
                    problems.append(f"{label}: hint has no {ANCHOR_MARKER!r} German anchor")
                problems.extend(injection_matches(label, [hint]))
                if key in hints:
                    problems.append(f"{label}: duplicate hint record")
                hints[key] = hint

    for key in sorted(expected - set(hints)):
        problems.append(f"{key[0]}#{key[1]} [{key[2]}]: missing swarm hint")
    for key in sorted(set(hints) - expected):
        problems.append(
            f"{key[0]}#{key[1]} [{key[2]}]: unexpected swarm hint "
            "(not a non-image en/ru/tr question)"
        )
    return hints


def _normalize_anchor(hint: str) -> str:
    """Tidy worker output: ensure the meaning clause ends with sentence
    punctuation before the `DE:` anchor (`… движения. DE: …`, not
    `… движения DE: …`) and collapse any doubled period a worker emitted."""
    hint = re.sub(r"\.\.+", ".", hint.strip())
    marker = hint.find(ANCHOR_MARKER)
    if marker <= 0:
        return hint
    prefix = hint[:marker].rstrip()
    suffix = hint[marker:]
    if not prefix:
        return suffix
    if prefix[-1] not in ".!?:":
        prefix += "."
    return f"{prefix} {suffix}"


def _override_anchor(hint: str, override: str) -> str:
    """Replace the German anchor tail with a hand-authored one, keeping the
    language-specific meaning prefix intact."""
    marker = hint.find(ANCHOR_MARKER)
    prefix = (hint[:marker] if marker > 0 else hint).rstrip()
    return f"{prefix} {ANCHOR_MARKER} {override}" if prefix else f"{ANCHOR_MARKER} {override}"


def cmd_merge() -> None:
    questions = load_questions()
    explanations = load_explanations()
    img = image_ids(questions)

    problems: list[str] = []

    expected = {
        (q["scope"], q["catalog_number"], lang)
        for q in questions
        if (q["scope"], q["catalog_number"]) not in img
        for lang in HINT_LANGS
    }
    swarm_hints = _collect_swarm_hints(expected, problems)

    # Apply edits in place.
    for e in explanations:
        key = (e["scope"], e["catalog_number"])
        if key in img:
            tmpl = IMAGE_TEMPLATE[e["lang"]]
            e["why"] = tmpl["why"]
            e["hint"] = tmpl["hint"]
        elif (e["scope"], e["catalog_number"], e["lang"]) in swarm_hints:
            hint = _normalize_anchor(
                swarm_hints[(e["scope"], e["catalog_number"], e["lang"])]
            )
            override = ANCHOR_OVERRIDES.get((e["scope"], e["catalog_number"]))
            if override:
                hint = _override_anchor(hint, override)
            e["hint"] = hint

    # Guard: no option-number reference survives in any image why/hint.
    for e in explanations:
        if (e["scope"], e["catalog_number"]) in img:
            for field in ("why", "hint"):
                m = IMAGE_NUMBER_REF.search(e[field])
                if m:
                    problems.append(
                        f"{e['scope']}#{e['catalog_number']} [{e['lang']}] {field}: "
                        f"option-number reference {m.group(0)!r}"
                    )

    # Script sanity mirrors tests/test_generated_content.py: aggregate all
    # why+hint per language (whys dominate, so German anchors in hints can't
    # tip a Cyrillic/Latin ratio).
    from pipelines.merge_swarm import LANGS

    for lang in LANGS:
        texts = [e["why"] for e in explanations if e["lang"] == lang]
        texts += [e["hint"] for e in explanations if e["lang"] == lang]
        problems.extend(script_problems(lang, texts))

    if problems:
        print(f"\n!! {len(problems)} problem(s):")
        for p in problems:
            print(f"   {p}")
        raise SystemExit("refusing to rewrite content/explanations.json — fix the problems above")

    explanations.sort(
        key=lambda e: (scope_sort_key(e["scope"]), e["catalog_number"], e["lang"])
    )
    EXPLANATIONS_PATH.write_text(
        json.dumps(explanations, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"rewrote {EXPLANATIONS_PATH.relative_to(ROOT)}: "
        f"{len(img)} image questions templated (x4 langs), "
        f"{len(swarm_hints)} non-image hints reworked"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("chunks", help="write swarm input files")
    sub.add_parser("merge", help="validate swarm outputs + rewrite explanations.json")
    args = parser.parse_args()
    if args.cmd == "chunks":
        cmd_chunks()
    elif args.cmd == "merge":
        cmd_merge()


if __name__ == "__main__":
    main()
