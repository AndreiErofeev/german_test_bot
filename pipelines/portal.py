"""Scrape answer options, the correct answer, and composite images from the
official BAMF interactive catalog (Oracle APEX app 514 at oet.bamf.de).

The published PDF does *not* mark which option is correct — every checkbox is
empty. The interactive portal does: each rendered question carries, per option,
a hidden "richtige Antwort =>" / "falsche Antwort =>" label. This module drives
the portal the way a browser does and reads those labels out.

Flow (reverse-engineered from the APEX HTML):
1. GET f?p=514:1:0 → establish a session, read the anti-tamper tokens.
2. POST wwv_flow.accept with P1_BUL_ID=<state> → lands on page 30 (the quiz).
3. Page 30's "Gehe zu Aufgabe" <select id=P30_ROWNUM> lists all 310 questions as
   option value=<pag_id> text=<question number>. Navigating is a page submit
   with p_request=P30_ROWNUM and P30_ROWNUM=<pag_id>.
4. Each rendered question exposes the 4 options (headers="ANTWORT") with their
   correctness (headers="RICHTIGE_ANTWORT") and the stem image id
   (F514_PAG_BILD). Image-based questions have a tall composite stem image
   (question text + numbered pictures); text questions render a short strip.

Be a polite client: sequential requests with a delay, no concurrency.
"""

from __future__ import annotations

import html
import json
import re
import time
from dataclasses import dataclass

import requests

from pipelines.bundesland import CODE_TO_BUL_ID

BASE = "https://oet.bamf.de/ords/oetut/"
APP = "514"
USER_AGENT = "german-test-bot catalog ingestion (one-time, polite study aid)"

# height (px) above which a stem image contains pictures rather than just a
# rendered text line or two → an image-based question. Text stems observed at
# 46–~140px; the shortest picture question at ~198px.
IMAGE_STEM_MIN_HEIGHT = 170

_ROW_RE = re.compile(
    r'headers="RICHTIGE_ANTWORT"[^>]*>(?P<mark>.*?)</td>.*?'
    r'headers="ANTWORT"[^>]*>(?P<ans>.*?)</td>',
    re.S,
)
_STEM_IMG_RE = re.compile(
    r"AUFGABENSTELLUNG_BILD.*?F514_PAG_THUMBNAIL,F514_PAG_BILD:,(\d+)", re.S
)
_TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class PortalQuestion:
    number: int  # 1..310 as shown on the portal
    options: list[str]
    correct_index: int
    stem_pag_id: str | None
    is_image: bool = False
    image_png: bytes | None = None
    image_size: tuple[int, int] | None = None


def _clean(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub("", fragment))).strip()


def _field(page: str, ident: str) -> str:
    m = re.search(rf'id="{ident}"[^>]*value="([^"]*)"', page)
    if not m:  # some tokens carry the value before the id attribute
        m = re.search(rf'value="([^"]*)"[^>]*id="{ident}"', page)
    # values such as pPageItemsProtected are HTML-escaped in the page (&#x2F; …);
    # APEX expects the decoded bytes back in the submit.
    return html.unescape(m.group(1)) if m else ""


class PortalClient:
    def __init__(self, delay: float = 0.4):
        self.delay = delay
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self.instance = ""
        self._page = ""  # latest page-30 HTML (source of the next submit's tokens)

    def _get(self, url: str) -> requests.Response:
        time.sleep(self.delay)
        r = self.session.get(url, timeout=60)
        r.raise_for_status()
        return r

    def _accept(self, step: str, item: str, value: str, request: str) -> str:
        """Submit one page item via wwv_flow.accept; return the resulting HTML."""
        salt = _field(self._page, "pSalt") or _field(self._page, "pPageSubmissionId")
        subid = _field(self._page, "pPageSubmissionId")
        prot = _field(self._page, "pPageItemsProtected")
        payload = {
            "pageItems": {
                "itemsToSubmit": [{"n": item, "v": value}],
                "protected": prot,
                "rowVersion": "",
                "formRegionChecksums": [],
            },
            "salt": salt,
        }
        time.sleep(self.delay)
        r = self.session.post(
            BASE + f"wwv_flow.accept?p_context={APP}:{step}:{self.instance}",
            data={
                "p_flow_id": APP,
                "p_flow_step_id": step,
                "p_instance": self.instance,
                "p_page_submission_id": subid,
                "p_request": request,
                "p_reload_on_submit": "A",
                "p_json": json.dumps(payload),
            },
            timeout=60,
            allow_redirects=False,
        )
        loc = r.headers.get("Location")
        if loc:
            return self._get(loc if loc.startswith("http") else BASE + loc).text
        return r.text

    def open_state(self, code: str) -> dict[int, str]:
        """Start a session, pick the Bundesland, land on the quiz page.

        Returns a mapping of question-number (1..310) -> pag_id.
        """
        self._page = self._get(BASE + f"f?p={APP}:1:0").text
        self.instance = _field(self._page, "pInstance")
        self._page = self._accept("1", "P1_BUL_ID", CODE_TO_BUL_ID[code], "SUBMIT")
        # after the submit the browser GETs page 30
        self._page = self._get(BASE + f"f?p={APP}:30:{self.instance}").text
        return self._rownum_map()

    def _rownum_map(self) -> dict[int, str]:
        mapping: dict[int, str] = {}
        select = re.search(r'id="P30_ROWNUM".*?</select>', self._page, re.S)
        if not select:
            raise RuntimeError("P30_ROWNUM select not found — portal layout changed")
        options = re.findall(r'<option value="([^"]+)"[^>]*>\s*(\d+)\s*</option>', select.group(0))
        for value, text in options:
            mapping[int(text)] = value
        return mapping

    def goto(self, pag_id: str) -> PortalQuestion:
        self._page = self._accept("30", "P30_ROWNUM", pag_id, "P30_ROWNUM")
        return self._parse_current()

    def _parse_current(self) -> PortalQuestion:
        page = self._page
        num = re.search(r"Aufgabe (\d+) von \d+", page)
        options: list[str] = []
        correct = -1
        for i, m in enumerate(_ROW_RE.finditer(page)):
            options.append(_clean(m.group("ans")))
            if "richtige" in m.group("mark"):
                correct = i
        stem = _STEM_IMG_RE.search(page)
        return PortalQuestion(
            number=int(num.group(1)) if num else -1,
            options=options,
            correct_index=correct,
            stem_pag_id=stem.group(1) if stem else None,
        )

    def fetch_image(self, pag_id: str) -> tuple[bytes, tuple[int, int]]:
        url = (
            BASE
            + f"f?p={APP}:30::APPLICATION_PROCESS=show_pag_bild:::"
            + f"F514_PAG_THUMBNAIL,F514_PAG_BILD:,{pag_id}"
        )
        data = self._get(url).content
        # PNG dimensions live in the IHDR chunk (bytes 16..24).
        size = (0, 0)
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            size = (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))
        return data, size
