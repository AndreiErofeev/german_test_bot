"""Bundesland identifiers, shared by the app (keyboards, question scopes)
and the ingestion pipeline.

- ``CODE`` — ISO 3166-2:DE-style two-letter code, used as the question ``scope``.
- ``NAME`` — the German name exactly as printed in the BAMF PDF section headers.
- ``BUL_ID`` — the internal id the oet.bamf.de portal uses in its P1_BUL_ID
  dropdown (harvested from the portal's page-1 HTML).

Lives in backend/core (not pipelines) so the app layer never depends on the
pipelines package; pipelines/bundesland.py re-exports for the pipeline code.
"""

# code -> (German name as in the PDF, portal BUL_ID)
BUNDESLAENDER: dict[str, tuple[str, str]] = {
    "BW": ("Baden-Württemberg", "2"),
    "BY": ("Bayern", "3"),
    "BE": ("Berlin", "4"),
    "BB": ("Brandenburg", "14"),
    "HB": ("Bremen", "5"),
    "HH": ("Hamburg", "6"),
    "HE": ("Hessen", "7"),
    "MV": ("Mecklenburg-Vorpommern", "17"),
    "NI": ("Niedersachsen", "8"),
    "NW": ("Nordrhein-Westfalen", "9"),
    "RP": ("Rheinland-Pfalz", "10"),
    "SL": ("Saarland", "11"),
    "SN": ("Sachsen", "16"),
    "ST": ("Sachsen-Anhalt", "13"),
    "SH": ("Schleswig-Holstein", "12"),
    "TH": ("Thüringen", "15"),
}

NAME_TO_CODE: dict[str, str] = {name: code for code, (name, _) in BUNDESLAENDER.items()}
CODE_TO_BUL_ID: dict[str, str] = {code: bul for code, (_, bul) in BUNDESLAENDER.items()}
STATE_CODES: list[str] = list(BUNDESLAENDER.keys())


def scope_sort_key(scope: str) -> tuple[int, str]:
    """Canonical question ordering: "general" first, then states alphabetically.

    Shared by pipelines/swarm_chunks.py (chunking) and pipelines/merge_swarm.py
    (final content sort) so both agree on the same (scope, catalog_number) order.
    """
    return (0, "") if scope == "general" else (1, scope)
