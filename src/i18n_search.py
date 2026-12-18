# KO overlay: Korean (Hangul / choseong) search over the Chinese game names.
"""Korean-aware search helpers for the KO overlay.

The application keeps searching, storing and comparing the Chinese originals.  These helpers only answer a few
questions for a search box whose query contains Hangul:

* ``matches(name, query)``: does the query occur in the Korean display form of ``name``?  Plain or
  space-insensitive substring, or initial consonants (a query made of choseong jamo such as "ㅇㄹㅇ", mixed
  queries such as "일ㄹ" allowed).  The text's own whitespace separates fields (a warehouse ``search_text`` joins
  name, suit, stats and tags with spaces): a query word is matched inside one field only, and a space typed in
  the query may stand for a field boundary.  A TERMS key that contains a space stays one field.  Text without
  CJK (team or character names the user typed) is one field: "고양이탐정" and "ㄱㅇㅇㅌㅈ" find "고양이 탐정".
* ``expand_query(query)`` / ``catalog_terms(query)``: which Chinese names (or Chinese words) does the Korean
  query stand for?  Used where the search runs on Chinese text that cannot be translated item by item (SQL
  ``LIKE`` filters, in-memory card filters).
* ``search_expanded_pages(...)``: a paged search over those terms with a bounded number of reads (one read of
  ``offset + limit`` rows per term, a time budget for adding terms, merged rows cached for paging).

All of them are no-ops unless the overlay is active (``src.i18n_display.is_active()``): ``matches`` returns False,
``expand_query`` returns ``[query]``, ``catalog_terms`` returns ``(query,)`` and the paged search is exactly the
caller's own fetch, so every caller keeps the upstream behaviour byte for byte (zh-CN: strict no-op).  Chinese and
pinyin queries never reach the Korean logic.

Data: ``src.i18n_data_ko`` (TERMS, CATEGORIES, EXACT_ONLY, STRICT_KEYS), read lazily at first use.  Import cost is
stdlib only; ``src`` modules are imported inside functions.  Code points are written as \\U escapes.
"""

from __future__ import annotations

import re
import sys
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Hashable, Iterable, Mapping, MutableMapping
from typing import Any, TypeVar

__all__ = [
    "CATALOG_MAX_TERMS",
    "CATALOG_SEARCH_BUDGET",
    "catalog_terms",
    "choseong",
    "expand_query",
    "is_korean_query",
    "korean_form",
    "matches",
    "merge_expanded",
    "search_expanded_pages",
]

T = TypeVar("T")

# Hangul syllables, compatibility jamo, conjoining jamo (and their extensions).
_HANGUL_RE = re.compile(
    "[\U00001100-\U000011ff\U00003130-\U0000318f\U0000a960-\U0000a97f\U0000ac00-\U0000d7a3\U0000d7b0-\U0000d7ff]"
)
_CJK = "\U00004e00-\U00009fff"
_CJK_RE = re.compile(f"[{_CJK}]")
_CJK_RUN_RE = re.compile(f"[{_CJK}]+")
_WHITESPACE_RE = re.compile(r"\s+")
# The 19 initial consonants as typed with a Korean keyboard (compatibility jamo), in syllable order.
_CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_SYLLABLE_BASE = 0xAC00
_SYLLABLES_PER_INITIAL = 588
# Search forms join the fields of a text with _FIELD (no query character can match it); while the term pass runs,
# the text's own whitespace is held as _BOUNDARY, a private-use character that the display layer's standalone-key
# rules treat exactly like a space (it is neither CJK, Hangul nor a word character).
_FIELD = "\x1f"
_FIELD_GAP = "\\x1f?"
_BOUNDARY = "\U0000e000"
# Keys that look like sentences or fragments are never offered as search candidates.
_SENTENCE_RE = re.compile("[。，；：！？、\n{}<>]")
_MAX_CANDIDATE_KEY_LENGTH = 24
# Category order for ranking candidates of equal match quality (unknown categories sort with "term").
_CATEGORY_RANK = {
    "character": 0, "fork": 1, "suit": 2, "drive": 2, "monster": 3, "item": 4, "element": 5, "stat": 5,
    "quality": 6, "fork-type": 6, "skill": 7, "awakening": 8, "resonance": 8, "reaction": 8, "fork-effect": 9,
    "official": 9, "misc": 10, "term": 10, "high-risk": 11, "exe-todo": 12, "native": 12,
}
# Static-catalog domains (provider keys and page keys) and the TERMS categories that name their records; a
# domain's own categories rank first among candidates of equal match quality.  Domains not listed (assets,
# sources, coverage, the global "all") keep the plain category order.
_DOMAIN_CATEGORIES: dict[str, frozenset[str]] = {
    "character": frozenset({"character"}),
    "reference_characters": frozenset({"character"}),
    "fork": frozenset({"fork", "fork-effect", "fork-type"}),
    "equipment": frozenset({"suit", "drive", "item", "stat", "quality"}),
    "monsters": frozenset({"monster", "clone", "abyss", "high-risk", "feast-label", "season", "place"}),
    "skills": frozenset({"skill", "awakening", "resonance", "character", "exe-todo"}),
    "effects": frozenset({"stat", "element", "skill", "awakening", "resonance", "fork-effect", "reaction", "term"}),
    "combat_mechanics": frozenset({"stat", "element", "term", "reaction"}),
    "formulas": frozenset({"stat", "element", "term"}),
    "counterfactual_models": frozenset({"awakening", "resonance", "fork-effect", "skill", "suit", "drive", "term"}),
}
# Covering words (see _TermIndex.covering_words): CJK runs of 2..12 characters standing for >= 3 candidate names.
_COVER_MIN_NAMES = 3
_COVER_MAX_LENGTH = 12
_COVER_MAX_WORDS = 4
_PROJECTION_MAX_LENGTH = 80
_CACHE_LIMIT = 20000
DEFAULT_EXPANSION_LIMIT = 16
# Paged catalog search: at most this many Chinese terms per query, and terms after the first are only read while
# the predicted end of the next read stays within the budget (seconds, measured from the search's start).
CATALOG_MAX_TERMS = 48
CATALOG_SEARCH_BUDGET = 0.2
CATALOG_CACHE_SIZE = 16


# ── activation ────────────────────────────────────────────────────────────────────────────────────────


def _overlay_active() -> bool:
    """True only after ``src.i18n_display.install("ko-KR")`` activated the overlay in this process.

    The display module is looked up in ``sys.modules`` instead of being imported: when it was never imported the
    overlay cannot be active, and a zh-CN run never pays for (or triggers) that import from a search box.
    """
    display = sys.modules.get("src.i18n_display")
    if display is None:
        return False
    probe = getattr(display, "is_active", None)
    if not callable(probe):
        return False
    try:
        return bool(probe())
    except Exception:
        return False


def is_korean_query(query: Any) -> bool:
    """True when ``query`` contains Hangul (syllables or jamo); activation is not considered."""
    return isinstance(query, str) and _HANGUL_RE.search(query) is not None


# ── Hangul helpers ────────────────────────────────────────────────────────────────────────────────────


def choseong(text: str) -> str:
    """Collapse every Hangul syllable of ``text`` to its initial consonant (compatibility jamo)."""
    out = []
    for ch in str(text or ""):
        code = ord(ch)
        if _SYLLABLE_BASE <= code <= 0xD7A3:
            out.append(_CHOSEONG[(code - _SYLLABLE_BASE) // _SYLLABLES_PER_INITIAL])
        else:
            out.append(ch)
    return "".join(out)


def _normalise_query(query: Any) -> str:
    return str(query or "").strip().casefold()


def _squash(text: str) -> str:
    """Drop whitespace so "치명 피해" and "치명피해" compare equal."""
    return "".join(text.split())


def _char_pattern(ch: str) -> str:
    """Regex for one query character: itself, or for an initial consonant also every syllable starting with it."""
    index = _CHOSEONG.find(ch)
    if index < 0:
        return re.escape(ch)
    first = _SYLLABLE_BASE + index * _SYLLABLES_PER_INITIAL
    return f"[{re.escape(ch)}{chr(first)}-{chr(first + _SYLLABLES_PER_INITIAL - 1)}]"


_PATTERN_CACHE: dict[str, re.Pattern[str] | None] = {}
_QUERY_CACHE: dict[str, re.Pattern[str]] = {}


def _initials_pattern(needle: str) -> re.Pattern[str] | None:
    """Regex for a (whitespace-free) query containing initial consonants, or None when it has none.

    Every compatibility initial matches itself or any syllable starting with it, every other character matches
    itself: "ㅇㄹㅇ" and "일ㄹ" both match "일로이".
    """
    cached = _PATTERN_CACHE.get(needle, False)
    if cached is not False:
        return cached  # type: ignore[return-value]
    pattern: re.Pattern[str] | None = None
    if any(ch in _CHOSEONG for ch in needle):
        pattern = re.compile("".join(_char_pattern(ch) for ch in needle))
    if len(_PATTERN_CACHE) > _CACHE_LIMIT:
        _PATTERN_CACHE.clear()
    _PATTERN_CACHE[needle] = pattern
    return pattern


def _query_pattern(needle: str) -> re.Pattern[str]:
    """Regex for a normalised query over a search form (fields joined by _FIELD).

    Each query word must lie inside one field (its characters never match _FIELD); between two words of the query
    one field boundary may be crossed.  Initial consonants match their syllables (see ``_initials_pattern``).
    """
    cached = _QUERY_CACHE.get(needle)
    if cached is not None:
        return cached
    pattern = re.compile(_FIELD_GAP.join("".join(_char_pattern(ch) for ch in word) for word in needle.split()))
    if len(_QUERY_CACHE) > _CACHE_LIMIT:
        _QUERY_CACHE.clear()
    _QUERY_CACHE[needle] = pattern
    return pattern


# ── Korean display form from i18n_data_ko.TERMS ───────────────────────────────────────────────────────


class _TermIndex:
    """Longest-match scanner over TERMS (keys compared casefolded) plus the ranked candidate list."""

    def __init__(
        self,
        terms: Mapping[str, str],
        categories: Mapping[str, str],
        exact_only: Iterable[str],
        strict_keys: Iterable[str],
    ) -> None:
        folded: dict[str, str] = {}
        for key, value in terms.items():
            if isinstance(key, str) and isinstance(value, str) and key:
                folded.setdefault(key.casefold(), value)
        # EXACT_ONLY keys (every single-character key, plus the data's own list) only count when they stand alone;
        # STRICT_KEYS among them also need a non-word boundary.  Same rules as src.i18n_display's term pass.
        standalone = ({key.casefold() for key in exact_only if isinstance(key, str)}
                      | {key for key in folded if len(key) == 1}) & folded.keys()
        strict = {key.casefold() for key in strict_keys if isinstance(key, str)} & standalone
        self.whole = folded
        self.multi = {key: value for key, value in folded.items() if key not in standalone}
        lengths: dict[str, set[int]] = {}
        for key in self.multi:
            lengths.setdefault(key[0], set()).add(len(key))
        self.lengths = {first: tuple(sorted(sizes, reverse=True)) for first, sizes in lengths.items()}
        loose = sorted(standalone - strict, key=lambda key: (-len(key), key))
        tight = sorted(strict, key=lambda key: (-len(key), key))
        self.singles = {key: folded[key] for key in standalone}
        self.loose_re = (
            re.compile(f"(?<![{_CJK}])(?:" + "|".join(map(re.escape, loose)) + f")(?![{_CJK}])")
            if loose else None
        )
        self.strict_re = (
            re.compile(
                f"(?<![\\w{_CJK}\U0000ac00-\U0000d7a3])(?:" + "|".join(map(re.escape, tight))
                + f")(?![\\w{_CJK}\U0000ac00-\U0000d7a3])"
            )
            if tight else None
        )
        # Squashed, casefolded Korean form of every translated key, for the covering-word check (keys kept in
        # Chinese, value == key, translate nothing: Exe kit names, whole description texts kept Chinese).
        self.rendered = {key: _squash(value.casefold()) for key, value in folded.items() if value.casefold() != key}
        # Candidate list for expand_query: (chinese key, korean casefolded, korean squashed, category rank, category).
        candidates = []
        for key, value in terms.items():
            if not isinstance(key, str) or not isinstance(value, str) or not key or not value:
                continue
            if len(key) > _MAX_CANDIDATE_KEY_LENGTH or key != key.strip() or _SENTENCE_RE.search(key):
                continue
            if not _HANGUL_RE.search(value):
                continue
            korean = value.strip().casefold()
            category = str(categories.get(key, "") or "")
            candidates.append((key, korean, _squash(korean), _CATEGORY_RANK.get(category, 11), category))
        self.candidates = tuple(candidates)

    def scan(self, text: str, boundary: str | None = None) -> str:
        """Korean form of an already casefolded ``text`` (same rules as the display layer's term pass).

        With ``boundary``, whitespace of ``text`` that no TERMS key consumed is replaced by ``boundary``: the
        search keeps the text's own fields apart with it, while a key containing a space stays one field.
        """
        hit = self.whole.get(text)
        if hit is not None:
            return hit

        def mark(chunk: str) -> str:
            return _WHITESPACE_RE.sub(boundary, chunk) if boundary else chunk

        parts: list[str] = []
        start = 0
        index = 0
        size = len(text)
        lengths = self.lengths
        multi = self.multi
        while index < size:
            matched = False
            options = lengths.get(text[index])
            if options:
                for length in options:
                    if index + length <= size:
                        value = multi.get(text[index:index + length])
                        if value is not None:
                            parts.append(mark(text[start:index]))
                            parts.append(value)
                            index += length
                            start = index
                            matched = True
                            break
            if not matched:
                index += 1
        if start:
            parts.append(mark(text[start:]))
            out = "".join(parts)
        else:
            out = mark(text)
        if self.singles and _CJK_RE.search(out):
            if self.loose_re is not None:
                out = self.loose_re.sub(lambda match: self.singles[match.group(0)], out)
            if self.strict_re is not None and _CJK_RE.search(out):
                out = self.strict_re.sub(lambda match: self.singles[match.group(0)], out)
        return out

    def fields(self, text: str) -> str:
        """Search form of a casefolded ``text``: its Korean form cut at the text's own whitespace, each field
        without spaces (translations add some), the fields joined by _FIELD."""
        out = self.scan(text, _BOUNDARY)
        return _FIELD.join(field for field in (_squash(part) for part in out.split(_BOUNDARY)) if field)

    def covering_words(self, needle: str, keys: Iterable[str]) -> tuple[str, ...]:
        """Chinese words that stand for ``needle`` (squashed, casefolded) in every TERMS name containing them.

        ``keys`` are the casefolded candidate names whose Korean form contains the query as text.  A word is a CJK
        run of 2 to 12 characters shared by at least _COVER_MIN_NAMES of them (most names first, then the longer
        word), and it is kept only when every translated TERMS key containing it renders with the query: 伤害 for
        피해 (every translation of a text with 伤害 shows 피해), never a word that some translation renders
        otherwise (提升: 증가 or 상승).  Keys kept in Chinese on purpose (value == key) translate nothing and do not
        count.  One LIKE search for the word then finds the rows of all those names (and rows where the word
        stands outside a name, also rows shown in Chinese), instead of one search per name.
        """
        names = sorted(set(keys))
        support: dict[str, int] = {}
        for name in names:
            words: set[str] = set()
            for run in _CJK_RUN_RE.findall(name):
                for length in range(2, min(len(run), _COVER_MAX_LENGTH) + 1):
                    for start in range(len(run) - length + 1):
                        words.add(run[start:start + length])
            for word in words:
                support[word] = support.get(word, 0) + 1
        chosen: list[str] = []
        covered: set[str] = set()
        for word, count in sorted(support.items(), key=lambda item: (-item[1], -len(item[0]), item[0])):
            if count < _COVER_MIN_NAMES or len(chosen) >= _COVER_MAX_WORDS:
                break
            if any(word in kept or kept in word for kept in chosen):
                continue
            fresh = [name for name in names if word in name and name not in covered]
            if len(fresh) < _COVER_MIN_NAMES:
                continue
            if any(word in key and needle not in rendered for key, rendered in self.rendered.items()):
                continue
            chosen.append(word)
            covered.update(fresh)
        return tuple(chosen)


_INDEX: _TermIndex | None = None
_INDEX_LOCK = threading.Lock()
_FORM_CACHE: dict[str, tuple[str, ...]] = {}
_CANDIDATE_CACHE: dict[tuple[str, str], tuple[tuple[str, int], ...]] = {}
_COVER_CACHE: dict[str, tuple[str, ...]] = {}


def _index() -> _TermIndex:
    global _INDEX
    index = _INDEX
    if index is not None:
        return index
    with _INDEX_LOCK:
        if _INDEX is None:
            try:
                from src import i18n_data_ko as data
            except Exception:  # the overlay data module is missing or broken: nothing to translate
                data = None
            _INDEX = _TermIndex(
                getattr(data, "TERMS", {}) or {},
                getattr(data, "CATEGORIES", {}) or {},
                getattr(data, "EXACT_ONLY", ()) or (),
                getattr(data, "STRICT_KEYS", ()) or (),
            )
        return _INDEX


def _reset_cache() -> None:
    """Drop the term index and caches (tests that swap ``src.i18n_data_ko`` call this)."""
    global _INDEX
    with _INDEX_LOCK:
        _INDEX = None
    _FORM_CACHE.clear()
    _CANDIDATE_CACHE.clear()
    _COVER_CACHE.clear()
    _PATTERN_CACHE.clear()
    _QUERY_CACHE.clear()


def korean_form(text: str) -> str:
    """Korean form of ``text`` from TERMS; the input is casefolded first (keys match case-insensitively)."""
    return _index().scan(str(text or "").casefold())


def _projected(text: str) -> str | None:
    """Upstream catalog projection of a short UI line, when the UI has one active; None when it changes nothing."""
    if len(text) > _PROJECTION_MAX_LENGTH or "\n" in text:
        return None
    projection = sys.modules.get("src.ui.common.display_projection")
    project = getattr(projection, "project", None)
    if not callable(project):
        return None
    try:
        value = project(text)
    except Exception:
        return None
    return value if isinstance(value, str) and value != text else None


def _search_forms(text: str) -> tuple[str, ...]:
    """Casefolded search forms of ``text``: the term pass field by field (see ``_TermIndex.fields``), plus the
    projected UI line as one field when the upstream catalog projection changes the whole line.

    Text without CJK is not game text joined from fields but text a user typed (a team name, a custom character
    name) or a Korean label: it is one field, its whole form squashed, so "고양이탐정" and "ㄱㅇㅇㅌㅈ" find
    "고양이 탐정".  That form is the field form without its separators, so it matches every query the field form
    matches; it replaces it.
    """
    cached = _FORM_CACHE.get(text)
    if cached is not None:
        return cached
    index = _index()
    folded = text.casefold()
    if _CJK_RE.search(folded) is None:
        forms = [_squash(index.scan(folded).casefold())]
    else:
        forms = [index.fields(folded).casefold()]
    projected = _projected(text)
    if projected is not None:
        forms.append(_squash(index.scan(projected.casefold()).casefold()))
    result = tuple(dict.fromkeys(form for form in forms if form))
    if len(_FORM_CACHE) > _CACHE_LIMIT:
        _FORM_CACHE.clear()
    _FORM_CACHE[text] = result
    return result


# ── public API ────────────────────────────────────────────────────────────────────────────────────────


def matches(name: str, query: str) -> bool:
    """True when a Hangul ``query`` matches the Korean display form of ``name``.

    Plain or space-insensitive substring, or initial consonants (a choseong query, also mixed with full
    syllables), inside one whitespace-separated field of a ``name`` that contains CJK (game text, possibly joined
    from several fields); a space in the query may cross into the next field.  A ``name`` without CJK (text the
    user typed) is one field: its spaces never block a match.  Always False when the overlay is inactive or the
    query has no Hangul, so callers can OR it with their upstream Chinese/pinyin rule without changing that rule.
    """
    needle = _normalise_query(query)
    if not needle or _HANGUL_RE.search(needle) is None or not _overlay_active():
        return False
    pattern = _query_pattern(needle)
    for form in _search_forms(str(name or "")):
        if pattern.search(form) is not None:
            return True
    return False


def _rank_candidates(needle: str, domain: str | None = None) -> tuple[tuple[str, int], ...]:
    """(chinese key, match tier) of every candidate for ``needle``, best first (see ``expand_query``)."""
    group = domain if domain in _DOMAIN_CATEGORIES else ""
    cache_key = (needle, group)
    cached = _CANDIDATE_CACHE.get(cache_key)
    if cached is not None:
        return cached
    relevant = _DOMAIN_CATEGORIES.get(group, frozenset())
    squashed = _squash(needle)
    pattern = _initials_pattern(squashed)
    ranked: list[tuple[bool, int, int, int, int, str]] = []
    for key, korean, korean_squashed, category_rank, category in _index().candidates:
        if korean == needle or korean_squashed == squashed:
            tier = 0
        elif korean.startswith(needle) or korean_squashed.startswith(squashed):
            tier = 1
        elif needle in korean:
            tier = 2
        elif squashed in korean_squashed:
            tier = 3
        elif pattern is not None and (found := pattern.search(korean_squashed)) is not None:
            tier = 4 if found.start() == 0 else 5
        else:
            continue
        # Text matches (tiers 0-3) before initial-consonant matches (4-5); inside each, the domain's own names
        # first, so a domain search reads its names before the time budget runs out.
        domain_rank = 0 if not relevant or category in relevant else 1
        ranked.append((tier >= 4, domain_rank, tier, category_rank, len(korean), key))
    ranked.sort()
    best: dict[str, int] = {}
    for _initials, _domain, tier, *_rest, key in ranked:
        best.setdefault(key, tier)
    result = tuple(best.items())
    if len(_CANDIDATE_CACHE) > _CACHE_LIMIT:
        _CANDIDATE_CACHE.clear()
    _CANDIDATE_CACHE[cache_key] = result
    return result


def _covering(needle: str, ranked: tuple[tuple[str, int], ...]) -> tuple[str, ...]:
    """Covering words for a query (cached); only candidates that contain the query as text (tiers 0-3) count."""
    cached = _COVER_CACHE.get(needle)
    if cached is not None:
        return cached
    squashed = _squash(needle)
    plain = [key.casefold() for key, tier in ranked if tier <= 3]
    result = _index().covering_words(squashed, plain) if len(plain) >= _COVER_MIN_NAMES else ()
    if len(_COVER_CACHE) > _CACHE_LIMIT:
        _COVER_CACHE.clear()
    _COVER_CACHE[needle] = result
    return result


def expand_query(query: str, *, limit: int | None = DEFAULT_EXPANSION_LIMIT, domain: str | None = None) -> list[str]:
    """``[query, *chinese_candidates]`` for a Hangul query while the overlay is active, else ``[query]``.

    Candidates are TERMS keys whose Korean form matches the query, best first: text matches (exact, prefix,
    substring, space-insensitive substring) before initial-consonant matches; inside each group the ``domain``'s
    own categories first (static-catalog domain key, see _DOMAIN_CATEGORIES), then the match tier, the category
    (characters, forks, suits, monsters, items, stats, skills, ...) and shorter names.  A candidate that contains
    an earlier one is dropped because it cannot add results to a substring search.  ``limit`` caps the candidates
    (None: all, without that pruning).
    """
    needle = _normalise_query(query)
    if not needle or _HANGUL_RE.search(needle) is None or not _overlay_active():
        return [query]
    ranked = [key for key, _tier in _rank_candidates(needle, domain)]
    if limit is None:
        return [query, *ranked]
    picked: list[str] = []
    for key in ranked:
        if len(picked) >= max(0, int(limit)):
            break
        if any(kept in key for kept in picked):
            continue
        picked.append(key)
    return [query, *picked]


def catalog_terms(
    query: str, *, domain: str | None = None, limit: int | None = CATALOG_MAX_TERMS,
) -> tuple[str, ...]:
    """Search terms for a substring search over Chinese text: ``(query,)`` unless the overlay is active and the
    Hangul query stands for Chinese names; then ``(*chinese_terms, query)``.

    The Chinese terms are the ranked candidates of ``expand_query`` (``domain`` ranks its own categories first),
    where a covering word replaces the names it stands for (伤害 for every 피해 name), and a term containing an
    earlier term is dropped (it cannot add substring hits); at most ``limit`` of them (None: all).  The query
    itself comes last: the game database holds no Hangul, so it only adds rows whose searched text is Korean UI
    text (labels the provider renders from the ko-KR catalog).
    """
    needle = _normalise_query(query)
    if not needle or _HANGUL_RE.search(needle) is None or not _overlay_active():
        return (query,)
    ranked = _rank_candidates(needle, domain)
    if not ranked:
        return (query,)
    words = _covering(needle, ranked)
    most = len(ranked) if limit is None else max(1, int(limit))
    terms: list[str] = []
    folded: list[str] = []
    for key, _tier in ranked:
        if len(terms) >= most:
            break
        key_folded = key.casefold()
        term = next((word for word in words if word in key_folded), key)
        term_folded = term.casefold()
        if any(kept in term_folded for kept in folded):
            continue
        terms.append(term)
        folded.append(term_folded)
    # A later, shorter term contained in an earlier one (零 after 零和博弈 when the domain ranks skills first)
    # finds all of its rows: it takes the earlier term's place, so no read is spent on a subset.
    ordered: list[str] = []
    for index in range(len(folded)):
        broadest = index
        for later in range(index + 1, len(folded)):
            if folded[later] in folded[broadest]:
                broadest = later
        if terms[broadest] not in ordered:
            ordered.append(terms[broadest])
    return (*ordered, query)


def merge_expanded(
    fetch: Callable[[str], Iterable[T]],
    query: str,
    *,
    key: Callable[[T], Any] | None = None,
    limit: int | None = None,
    sort_key: Callable[[T], Any] | None = None,
    max_terms: int | None = None,
    domain: str | None = None,
) -> Any:
    """Run ``fetch`` for a query and the Chinese terms it stands for (``catalog_terms``), merge unique results.

    With an inactive overlay or a non-Korean query this is exactly ``fetch(query)`` (same call, same result
    object).  Otherwise the query is fetched first, then each term (all of them unless ``max_terms``); results
    keep that order (or ``sort_key``) and are cut to ``limit``.  Meant for in-memory filters, where a fetch costs
    well under a millisecond (the mechanics gallery: 615 terms for "ㄱ" in a few milliseconds).
    """
    terms = catalog_terms(query, domain=domain, limit=max_terms)
    if len(terms) <= 1:
        return fetch(query)
    seen: set[Any] = set()
    merged: list[T] = []
    for term in (query, *terms[:-1]):
        for item in fetch(term):
            marker = key(item) if key is not None else item
            if marker in seen:
                continue
            seen.add(marker)
            merged.append(item)
    if sort_key is not None:
        merged.sort(key=sort_key)
    return tuple(merged if limit is None else merged[:max(0, int(limit))])


# ── paged search (static catalog) ─────────────────────────────────────────────────────────────────────


class _TermRows:
    """Rows read so far for one search term (in the order ``fetch_page`` returns them)."""

    __slots__ = ("term", "rows", "total", "done")

    def __init__(self, term: str) -> None:
        self.term = term
        self.rows: list[Any] = []
        self.total = 0
        self.done = False


class _MergedSearch:
    """The rows of one Korean search: every term's rows in term order, duplicates dropped (by ``key``).

    ``open`` reads the first page (``offset + limit`` rows) of each term, adding terms while the time budget
    lasts; terms it does not reach are left out for good, so later pages of the same search stay consistent.
    ``fill`` merges in term order and reads further rows of a term only when a page needs them.
    """

    def __init__(self, key: Callable[[Any], Any]) -> None:
        self.key = key
        self.terms: list[_TermRows] = []
        self.dropped: tuple[str, ...] = ()
        self.merged: list[Any] = []
        self.seen: set[Any] = set()
        self.cursor = 0
        self.used = 0
        self.template: Any = None
        self.reads = 0

    def _read(self, fetch: Callable[[str, int, int], Any], rows: _TermRows, size: int) -> None:
        page = fetch(rows.term, len(rows.rows), size)
        self.reads += 1
        if self.template is None:
            self.template = page
        items = tuple(getattr(page, "items", ()) or ())
        rows.rows.extend(items)
        rows.total = max(int(getattr(page, "total", 0) or 0), len(rows.rows))
        rows.done = not items or len(rows.rows) >= rows.total

    def open(
        self,
        fetch: Callable[[str, int, int], Any],
        terms: tuple[str, ...],
        size: int,
        budget: float,
        clock: Callable[[], float],
        started: float,
    ) -> None:
        spent: list[float] = []
        for index, term in enumerate(terms):
            if index and clock() - started + sum(spent) / len(spent) > budget:
                self.dropped = terms[index:]
                break
            rows = _TermRows(term)
            begun = clock()
            self._read(fetch, rows, size)
            spent.append(max(0.0, clock() - begun))
            self.terms.append(rows)

    def fill(self, fetch: Callable[[str, int, int], Any], wanted: int, cap: int, step: int) -> None:
        while len(self.merged) < wanted and self.cursor < len(self.terms):
            rows = self.terms[self.cursor]
            if self.used >= len(rows.rows):
                if rows.done:
                    self.cursor += 1
                    self.used = 0
                else:
                    self._read(fetch, rows, max(1, min(cap, max(step, wanted - len(self.merged)))))
                continue
            item = rows.rows[self.used]
            self.used += 1
            marker = self.key(item)
            if marker not in self.seen:
                self.seen.add(marker)
                self.merged.append(item)

    def total(self) -> int:
        """Rows merged so far, plus the distinct rows already read but not merged, plus the rows the terms
        reported but nobody read yet (they may repeat earlier rows): exact once every term is read to the end."""
        pending: set[Any] = set()
        unread = 0
        for index in range(self.cursor, len(self.terms)):
            rows = self.terms[index]
            for item in rows.rows[self.used if index == self.cursor else 0:]:
                marker = self.key(item)
                if marker not in self.seen:
                    pending.add(marker)
            unread += max(0, rows.total - len(rows.rows))
        return len(self.merged) + len(pending) + unread


def search_expanded_pages(
    fetch_page: Callable[[str, int, int], Any],
    query: str,
    *,
    offset: int,
    limit: int,
    key: Callable[[Any], Any],
    domain: str | None = None,
    terms: tuple[str, ...] | None = None,
    cache: MutableMapping[Hashable, Any] | None = None,
    cache_key: Hashable | None = None,
    cache_size: int = CATALOG_CACHE_SIZE,
    max_terms: int = CATALOG_MAX_TERMS,
    budget: float = CATALOG_SEARCH_BUDGET,
    page_cap: int | None = None,
    clock: Callable[[], float] | None = None,
) -> Any:
    """Paged search (``fetch_page(term, offset, limit) -> page``) over a Korean query's Chinese terms.

    ``page`` must expose ``items`` and ``total`` and be constructible as ``type(page)(items=..., total=...,
    offset=..., limit=...)`` (``CatalogPage``).  Inactive overlay, non-Korean query or no Chinese term: exactly
    ``fetch_page(query, offset, limit)``.  Otherwise (``terms`` default: ``catalog_terms(query, domain=domain)``):

    * each term is read once for ``offset + limit`` rows (at most ``page_cap`` per read), never paged through;
      a later page reads only the further rows it needs;
    * the first term is always read; each further term only while the time already spent plus the mean read time
      stays within ``budget`` seconds (the global search over every provider usually reads one term, a
      single-domain search many);
    * rows merge in term order without duplicates (by ``key``); ``total`` counts the merged rows plus the rows the
      read terms still report (exact once they are all read);
    * with ``cache`` and ``cache_key`` (caller: domain, query and the frozen release) the merged state is kept
      (LRU, ``cache_size`` entries), so paging back and forth never repeats a read.
    """
    if terms is None:
        terms = catalog_terms(query, domain=domain, limit=max_terms)
    if len(terms) <= 1:
        return fetch_page(query, offset, limit)
    clock = clock or time.perf_counter
    started = clock()
    safe_offset = max(0, int(offset))
    safe_limit = max(1, int(limit))
    wanted = safe_offset + safe_limit
    cap = max(1, int(page_cap)) if page_cap else wanted
    state = cache.get(cache_key) if cache is not None and cache_key is not None else None
    if state is None:
        state = _MergedSearch(key)
        state.open(fetch_page, tuple(terms), min(cap, wanted), budget, clock, started)
        if cache is not None and cache_key is not None:
            cache[cache_key] = state
            while len(cache) > max(1, int(cache_size)):
                del cache[next(iter(cache))]
    elif isinstance(cache, OrderedDict):
        cache.move_to_end(cache_key)
    state.fill(fetch_page, wanted, cap, safe_limit)
    return type(state.template)(
        items=tuple(state.merged[safe_offset:wanted]),
        total=state.total(),
        offset=safe_offset,
        limit=safe_limit,
    )
