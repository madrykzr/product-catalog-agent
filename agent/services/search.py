"""Hybrid product search: meaning (embeddings) plus keywords, in one score.

Banking picture: credit scoring. Several signals, each with a weight, added into
one score. A clear high score is auto approved (auto select). A close call goes
to a human (we ask the user).

    score = W_semantic * semantic        (0 to 1, "same meaning?")
          + W_keyword  * keyword         (0 to 1, "same words or code?")
          + exact bonus                  (whole code or whole name typed)
          + both bonus                   (the two methods agree)

We do not call CatalogService.search(): its category filter does nothing and its
ranking loses words that end a sentence. We rank all_products() ourselves.
"""

from __future__ import annotations

import re
import threading
import unicodedata
from dataclasses import dataclass, replace

import numpy as np

from .catalog_access import Catalog

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@dataclass(frozen=True)
class Weights:
    semantic: float = 0.65
    keyword: float = 0.35
    exact_code: float = 0.50   # a code is a stronger identifier than a name,
    exact_name: float = 0.35   # like an account number beats a customer name
    both: float = 0.10
    auto_score: float = 0.70   # top score must reach this to auto select
    auto_margin: float = 0.15  # and beat the second result by this much
    semantic_floor: float = 0.30  # below both floors a product is not a match
    keyword_floor: float = 0.34
    show_ratio: float = 0.50   # list a choice only if it scores half the best one


# Section 5 of the brief: the ONE tuning change is the semantic/keyword balance.
BEFORE_TUNING = Weights(semantic=0.50, keyword=0.50)
AFTER_TUNING = Weights()


# ---------------------------------------------------------------- text cleaning

_DASHES = re.compile(r"[‐-―−]")
_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+[a-z]*)?")
# Both id formats in the catalog: P-0001 (also typed p0001 or p 0001) and 0090012.
_PRODUCT_ID = re.compile(r"(?<![a-z0-9])(?:p[\s_-]*\d{4}|\d{7})(?![a-z0-9])")
_UNITS = [
    (re.compile(r"(\d)\.0(?!\d)"), r"\1"),                    # 6.0mm  -> 6mm
    (re.compile(r"(\d)\s*(?:watts?)\b"), r"\1w"),             # 18 watt -> 18w
    (re.compile(r"(\d)\s*(?:amps?|amperes?)\b"), r"\1a"),     # 63 amp  -> 63a
    (re.compile(r"(\d)\s*(?:metres?|meters?)\b"), r"\1m"),    # 5 metre -> 5m
    (re.compile(r"(\d)\s+mm\b"), r"\1mm"),
]
_STOPWORDS = {
    "a", "an", "the", "for", "with", "of", "and", "or", "to", "i", "need",
    "want", "some", "me", "please", "find", "show", "looking",
}


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = _DASHES.sub("-", text).lower().strip()  # P-0024 uses long dashes
    for pattern, repl in _UNITS:
        text = pattern.sub(repl, text)
    return " ".join(text.split())


def has_product_id(text: str) -> bool:
    return bool(_PRODUCT_ID.search(normalise(text)))


def compact(text: str) -> str:
    """Letters and digits only, so 'WD-40' and 'wd40' look the same."""
    return re.sub(r"[^a-z0-9]", "", normalise(text))


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(normalise(text))


def _token_hits(query_token: str, field_tokens: set[str]) -> str | None:
    """Return the field token matched by one query word, or None."""
    if query_token in field_tokens:
        return query_token
    for field_token in sorted(field_tokens):
        if len(query_token) >= 3 and not query_token.isdigit() \
                and field_token.startswith(query_token):
            return field_token                       # vent -> vented
        if query_token.isdigit() and re.fullmatch(query_token + r"[a-z]+", field_token):
            return field_token                       # 50 -> 50mm
    if query_token.endswith("s") and query_token[:-1] in field_tokens:
        return query_token[:-1]                      # gloves -> glove
    return None


def keyword_score(query: str, product: dict) -> float:
    """Keyword match on name and code only. 0 to 1."""
    words = [t for t in tokens(query) if t not in _STOPWORDS]
    if not words:
        return 0.0
    name_tokens = set(tokens(product["name"]))
    field_tokens = name_tokens | set(tokens(product["code"]))
    matched = [_token_hits(w, field_tokens) for w in words]
    recall = sum(m is not None for m in matched) / len(words)
    precision = len({m for m in matched if m} & name_tokens) / max(len(name_tokens), 1)
    score = 0.8 * recall + 0.2 * precision if recall else 0.0

    squashed = compact(query)
    if len(squashed) >= 4 and (
        squashed in compact(product["name"]) or squashed in compact(product["code"])
    ):
        score = max(score, 0.9)                      # substring match
    return round(min(score, 1.0), 4)


def exact_match(query: str, product: dict) -> str | None:
    squashed = compact(query)
    if not squashed:
        return None
    if squashed == compact(product["code"]):
        return "code"
    if squashed == compact(product["name"]):
        return "name"
    return None


# ------------------------------------------------------------------- embeddings

class SentenceTransformerEmbedder:
    """Runs on your own PC. Downloads the model once, then works offline."""

    def __init__(self, model_name: str = MODEL_NAME) -> None:
        from sentence_transformers import SentenceTransformer  # slow import

        self._model = SentenceTransformer(model_name)
        # A batch request can run two searches on two threads at once.
        self._lock = threading.Lock()

    def encode(self, texts: list[str]) -> np.ndarray:
        with self._lock:
            return self._model.encode(
                texts, normalize_embeddings=True, show_progress_bar=False
            )


# ----------------------------------------------------------------------- search

@dataclass
class Hit:
    product: dict
    score: float
    semantic: float
    keyword: float
    exact: str | None

    @property
    def confidence(self) -> float:
        return round(min(self.score, 1.0), 2)


class HybridSearch:
    def __init__(self, catalog: Catalog | None = None, embedder=None,
                 weights: Weights = AFTER_TUNING) -> None:
        """embedder=None means keyword only. Used by tests, never by the agent."""
        self.catalog = catalog or Catalog()
        self.weights = weights
        self.embedder = embedder
        self.products = self.catalog.all_products()
        self._matrix = None
        if embedder is not None:
            self._matrix = embedder.encode([
                f'{p["name"]}. {p["category"]}. {p["description"]}'
                for p in self.products
            ])

    def with_weights(self, **changes) -> "HybridSearch":
        other = object.__new__(type(self))
        other.__dict__.update(self.__dict__)
        other.weights = replace(self.weights, **changes)
        return other

    def semantic_scores(self, query: str) -> dict[str, float]:
        if self._matrix is None:
            return {}
        vector = self.embedder.encode([query])[0]
        sims = self._matrix @ vector          # cosine, vectors are normalised
        return {p["id"]: float(max(s, 0.0)) for p, s in zip(self.products, sims)}

    def rank(self, query: str, semantic: dict[str, float] | None = None) -> list[Hit]:
        """All matching products, best first. Empty list means no match."""
        if not (query or "").strip():
            return []
        # Ids are deliberately NOT searchable, by keyword or by meaning. Otherwise
        # the model could "search" an id it made up and get it onto the approved
        # list of the invented id guard.
        if has_product_id(query):
            return []
        if semantic is None:
            semantic = self.semantic_scores(query)
        w = self.weights
        hits: list[Hit] = []
        for product in self.products:
            sem = semantic.get(product["id"], 0.0)
            kw = keyword_score(query, product)
            exact = exact_match(query, product)
            if not exact and kw < w.keyword_floor and sem < w.semantic_floor:
                continue
            score = w.semantic * sem + w.keyword * kw
            if exact == "code":
                score += w.exact_code
            elif exact == "name":
                score += w.exact_name
            if kw >= w.keyword_floor and sem >= w.semantic_floor:
                score += w.both
            hits.append(Hit(product, round(score, 4), round(sem, 4), kw, exact))
        hits.sort(key=lambda h: (-h.score, h.product["id"]))
        return hits

    def choices(self, hits: list[Hit]) -> list[Hit]:
        """Products worth showing the user: none far below the best one."""
        if not hits:
            return []
        cut = hits[0].score * self.weights.show_ratio
        return [h for h in hits if h.score >= cut]

    def meaning_only(self, hits: list[Hit]) -> bool:
        """True when no typed word matches the best product's name or code."""
        return bool(hits) and hits[0].exact is None \
            and hits[0].keyword < self.weights.keyword_floor

    def is_confident(self, hits: list[Hit]) -> bool:
        """Auto select only if the winner is strong AND clearly ahead."""
        # Two exact matches are like one reference number on two accounts:
        # never pick for the user, however far ahead one of them is.
        if sum(h.exact is not None for h in hits) > 1:
            return False
        if not hits or hits[0].score < self.weights.auto_score:
            return False
        if len(hits) == 1:
            return True
        return hits[0].score - hits[1].score >= self.weights.auto_margin
