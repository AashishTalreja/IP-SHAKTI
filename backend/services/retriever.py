"""
Chroma retrieval wrapper.

Key design decisions (from user architectural review):

1. Abstention is based on similarity quality, not chunk count alone:
     - max_similarity < SIMILARITY_THRESHOLD           → abstain
     - relevant chunks (above threshold) < MIN_RELEVANT_CHUNKS → abstain
   This avoids the failure mode where 15 mediocre chunks all pass a count check.

2. Returns chunks with normalised similarity scores (0–1, higher = more relevant).
   Downstream score_confidence node can inspect these values individually.

3. document_id is preserved in every ChunkResult — this is the stable key
   for /verify-act and /pdf/{document_id} lookups. source_pdf_path is never
   returned to the frontend.

4. The two Chroma collections are initialised lazily and cached module-level.
   EMBEDDING_MODEL must match what was used during ingestion — verified via env var.
"""

from __future__ import annotations

import os
import json
import re
from typing import Optional

import math
import collections

import numpy as np
from langchain_chroma import Chroma

# Shared normalized embeddings shim (L2-normalizes all vectors, asserts norm~1 at startup)
from services.embeddings import FastEmbedEmbeddings


# ── Configuration (all tunable via .env without code changes) ──────────────────

# Keep the vector store OUT of OneDrive/Dropbox-synced folders: sync clients lock
# files mid-write and Chroma's HNSW files silently fail to persist (this is what
# corrupted the earlier index). Set CHROMA_DB_DIR in .env to a local path.
CHROMA_DB_DIR = os.path.abspath(
    os.getenv("CHROMA_DB_DIR") or os.path.join(os.path.dirname(__file__), "..", "..", "chroma_db")
)
REGISTRY_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "registry.json")
)

EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-large")

# Suffix appended to collection names. Set to '_v2' after running migrate_vectors.py,
# or '' to use legacy l2 collections (not recommended).
COLLECTION_SUFFIX: str = os.getenv("COLLECTION_SUFFIX", "_v2")

# Abstention gate thresholds baked from calibration.
# SIMILARITY_FLOOR: minimum top-1 cosine similarity to allow an answer.
# SCORE_MARGIN: top-1 must exceed median of candidate pool by at least this.
# HIGH_CONFIDENCE_FLOOR: if top-1 >= this, skip the margin check entirely.
#   Calibration data (fix.txt): e5-large cosine sits ~0.82-0.90 relevant vs
#   ~0.72-0.78 unrelated, so 0.84 is solidly in the relevant zone.
# Recalibrated for the v4 index (contextual chunk headers) with eval/calibrate_gate.py,
# whose queries are disjoint from the golden test set: in-scope top-1 >= 0.830,
# off-topic <= 0.798.
SIMILARITY_FLOOR: float = float(os.getenv("SIMILARITY_FLOOR", "0.815"))
SCORE_MARGIN: float = float(os.getenv("SCORE_MARGIN", "0.05"))
HIGH_CONFIDENCE_FLOOR: float = float(os.getenv("HIGH_CONFIDENCE_FLOOR", "0.825"))
# Legacy aliases so existing env vars still work.
SIMILARITY_THRESHOLD: float = SIMILARITY_FLOOR
MIN_RELEVANT_CHUNKS: int = int(os.getenv("MIN_RELEVANT_CHUNKS", "2"))
STRONG_SIMILARITY: float = float(os.getenv("STRONG_SIMILARITY", "0.70"))

# Top-k chunks to retrieve per jurisdiction per query
DEFAULT_K: int = int(os.getenv("RETRIEVAL_K", "8"))


# ── Lazy-initialised Chroma handles (thread-safe) ────────────────────────────
# ChromaDB PersistentClient uses SQLite which is not safe for concurrent
# multi-threaded writes/reads during initialisation.  A module-level lock
# guards the one-time init; after that reads are safe because Chroma's
# query path is read-only with respect to the collection metadata.

import threading as _threading
_chroma_init_lock = _threading.Lock()

_national: Optional[Chroma] = None
_international: Optional[Chroma] = None


_embeddings: Optional[FastEmbedEmbeddings] = None


def _build_collection(name: str) -> Chroma:
    # One model instance shared by both collections (e5-large is ~2 GB in memory).
    global _embeddings
    if _embeddings is None:
        _embeddings = FastEmbedEmbeddings(model_name=EMBEDDING_MODEL)
    col = Chroma(
        collection_name=name,
        embedding_function=_embeddings,
        persist_directory=CHROMA_DB_DIR,
        collection_metadata={"hnsw:space": "cosine"},
    )
    # Cache the actual space from live collection metadata.
    meta = col._collection.metadata or {}
    col._hnsw_space = meta.get("hnsw:space", "cosine").lower()
    return col


def _get_national() -> Chroma:
    global _national
    if _national is None:
        with _chroma_init_lock:
            if _national is None:   # double-checked locking
                _national = _build_collection("ip_sakti_national_current" + COLLECTION_SUFFIX)
    return _national


def _get_international() -> Chroma:
    global _international
    if _international is None:
        with _chroma_init_lock:
            if _international is None:
                _international = _build_collection("ip_sakti_international_current" + COLLECTION_SUFFIX)
    return _international


def _eager_init_collections() -> None:
    """Pre-warm both collections at module load so parallel threads never race."""
    try:
        _get_national()
        _get_international()
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("Chroma eager-init failed: %s", e)

_eager_init_collections()


# ── Distance → similarity ──────────────────────────────────────────────────────

def distance_to_similarity(distance: float, space: Optional[str] = None) -> float:
    """
    Convert a Chroma distance into cosine similarity in [0, 1].

    cosine space: Chroma reports (1 - cosine_sim) in [0, 1]. sim = 1 - d.
    l2 space (normalized vectors only): Chroma reports squared-L2 (d^2).
      For unit vectors: d^2 = 2*(1-cosine_sim), so sim = 1 - d/2.
      d > 4.0 means unnormalized vectors — logged as an error (should have
      been caught by the startup assertion in embeddings.py).
    """
    import logging as _logging
    d = float(distance)
    space = (space or "cosine").lower()
    if space in ("cosine", "cos"):
        sim = 1.0 - d
    else:
        # l2: d is squared-L2
        if d > 4.0:
            _logging.getLogger(__name__).error(
                "distance_to_similarity: d=%.4f > 4.0 in l2 space. "
                "Vectors are likely unnormalized. Check embeddings shim.", d
            )
        sim = 1.0 - (d / 2.0)
    return max(0.0, min(1.0, sim))


def _chunk_dict(doc, distance: Optional[float], *, source: str = "chroma", sim_cap: Optional[float] = None) -> dict:
    raw_distance = None if distance is None else float(distance)
    if raw_distance is None:
        similarity: Optional[float] = None
    else:
        similarity = distance_to_similarity(raw_distance)
    if sim_cap is not None and similarity is not None:
        similarity = min(similarity, sim_cap)
    meta = doc.metadata if hasattr(doc, "metadata") else {}
    return {
        "chunk_id": meta.get("chunk_id", ""),
        "document_id": meta.get("document_id", ""),
        "content": doc.page_content if hasattr(doc, "page_content") else str(doc),
        "metadata": {
            "act_name": meta.get("act_name", ""),
            "act_id": meta.get("act_id", ""),
            "section_or_article": meta.get("section_or_article", ""),
            "page_start": meta.get("page_start", 1),
            "page_end": meta.get("page_end", 1),
            "version": meta.get("version", ""),
            "source_type": meta.get("source_type", ""),
            "jurisdiction": meta.get("jurisdiction", ""),
            "language": meta.get("language", "en"),
            "last_verified_date": meta.get("last_verified_date", ""),
            # Preserve internal routing flags so is_sufficient_coverage can see them
            "_is_direct_shortcut": meta.get("_is_direct_shortcut", False),
        },
        "similarity": round(similarity, 4) if similarity is not None else None,
        "raw_distance": raw_distance,
        "source": source,
    }


def _chunk_from_get(meta: dict, doc_text: str) -> dict:
    """Build a chunk dict for keyword-fallback results. similarity is None."""
    return {
        "chunk_id": meta.get("chunk_id", ""),
        "document_id": meta.get("document_id", ""),
        "content": doc_text,
        "metadata": {
            "act_name": meta.get("act_name", ""),
            "act_id": meta.get("act_id", ""),
            "section_or_article": meta.get("section_or_article", ""),
            "page_start": meta.get("page_start", 1),
            "page_end": meta.get("page_end", 1),
            "version": meta.get("version", ""),
            "source_type": meta.get("source_type", ""),
            "jurisdiction": meta.get("jurisdiction", ""),
            "language": meta.get("language", "en"),
            "last_verified_date": meta.get("last_verified_date", ""),
        },
        "similarity": None,
        "raw_distance": None,
        "source": "keyword",
    }


def _parse_section_ref(text: str):
    """
    Parse a section reference from either a query string or a metadata label.
    '3(p)'                          -> ('3', 'p')
    'section 3(p)'                  -> ('3', 'p')
    'Section 3: What are not...'    -> ('3', None)
    Returns (base_num, clause) or (None, None).
    """
    m = re.search(r'section\s+([0-9a-zA-Z]+)(?:\(([a-zA-Z0-9]+)\))?', text, re.IGNORECASE)
    if m:
        return m.group(1).lower(), (m.group(2).lower() if m.group(2) else None)
    m2 = re.match(r'^([0-9]+)(?:\(([a-zA-Z0-9]+)\))?$', text.strip())
    if m2:
        return m2.group(1), (m2.group(2).lower() if m2.group(2) else None)
    return None, None


def _section_anchor_match(chunk: dict, query_act: Optional[str], base_num: str, clause: Optional[str]) -> bool:
    """
    Return True if chunk matches act + base section number.
    Clause presence in content is a confidence boost, not required.
    Act name match is required if query_act is provided.
    """
    meta = chunk.get("metadata", {})
    chunk_act = meta.get("act_name", "").lower()
    if query_act and query_act.lower() not in chunk_act:
        return False
    meta_base, _ = _parse_section_ref(meta.get("section_or_article", ""))
    return meta_base == base_num


def _has_section_anchor(chunks: list[dict], task_question: str, query_act: Optional[str] = None) -> bool:
    """Return True if any chunk matches a section ref found in task_question."""
    section_refs = re.findall(r'section\s+([0-9a-zA-Z()+]+)', task_question, re.IGNORECASE)
    if not section_refs:
        return False
    for ref in section_refs:
        base, clause = _parse_section_ref(ref)
        if base is None:
            continue
        for c in chunks:
            if _section_anchor_match(c, query_act, base, clause):
                return True
    return False


# ── Registry cache ─────────────────────────────────────────────────────────────

_registry_cache: dict = {"mtime": None, "data": {}}


def _load_registry() -> dict:
    """registry.json, re-read only when the file changes (was re-read on every query)."""
    try:
        mtime = os.path.getmtime(REGISTRY_PATH)
    except OSError:
        return {}
    if _registry_cache["mtime"] != mtime:
        try:
            with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
                _registry_cache["data"] = json.load(f)
            _registry_cache["mtime"] = mtime
        except (OSError, json.JSONDecodeError):
            pass
    return _registry_cache["data"]


def _corpus_folder(entry: dict) -> str:
    """'Corpus/national/ayush/acts/...' -> 'ayush'."""
    parts = (entry.get("source_pdf_path") or "").split("/")
    return parts[2] if len(parts) > 2 else ""


# ── Scope: which documents a task's domains point at ──────────────────────────
# Derived from the Corpus folder layout instead of hard-coded act names, so a
# newly ingested act (or a renamed one) is picked up automatically.

_DOMAIN_FOLDERS: dict[str, dict[str, set[str]]] = {
    "national": {
        "patent": {"patents", "trademarks", "copyright"},
        "biodiversity": {"biodiversity"},
        "regulatory": {"ayush", "food_fssai", "general"},
    },
    "international": {
        "patent": {"patents", "trademarks", "wipo", "wto"},
        "international_ip": {"patents", "trademarks", "wipo", "wto"},
        "biodiversity": {"biodiversity", "wipo"},
        "regulatory": {"food"},
    },
}

# Regulatory folder that governs each formulation category.
_CATEGORY_FOLDERS: dict[str, set[str]] = {
    "cosmetic": {"ayush"},
    "ayurveda_aahar": {"food_fssai"},
    "classical": {"ayush"},
    "phytopharmaceutical": {"ayush"},
    "proprietary": {"ayush"},
    "new_drug": {"ayush"},
}

# Short names people use for acts in questions → registry act_name.
_ACT_ALIASES: dict[str, str] = {
    "patents act": "Patents Act 1970",
    "patent act": "Patents Act 1970",
    "trade marks act": "Trade Marks Act 1999",
    "trademarks act": "Trade Marks Act 1999",
    "trade mark act": "Trade Marks Act 1999",
    "geographical indications": "Geographical Indications Of Goods Act 1999",
    "gi act": "Geographical Indications Of Goods Act 1999",
    "copyright act": "Copyright Act 1957",
    "designs act": "Design Act",
    "design act": "Design Act",
    "biological diversity act": "Biological Diversity Act",
    "biodiversity act": "Biological Diversity Act",
    "biological diversity rules": "Biological Diversity Rules",
    "plant varieties": "Protection Of Plant Varieties And Farmers Rights Act",
    "drugs and cosmetics act": "Drugs And Cosmetics Act 1940",
    "drugs and cosmetics rules": "Drugs and Cosmetics Rules, 1945",
    "drugs rules": "Drugs and Cosmetics Rules, 1945",
    "schedule t": "Drugs and Cosmetics Rules, 1945",
    "magic remedies": "Drugs And Magic Remedies Act 1954",
    "food safety and standards act": "Food Safety And Standards Act",
    "ayurveda aahara": "Food Safety And Standards Ayurveda Aahara Regulations 2022",
    "nutraceutical": "FSSAI Regulations for Nutraceuticals and Health Supplements, 2021",
    "trips": "Trips Agreement",
    "patent cooperation treaty": "Patent Cooperation Treaty 1970",
    "pct": "Patent Cooperation Treaty 1970",
    "budapest": "Budapest Treaty",
    "convention on biological diversity": "Convention Of Biological Diversity 1992",
    "cbd": "Convention Of Biological Diversity 1992",
    "nagoya": "Nagoya Protocol On Access And Benefit Sharing",
    "madrid": "Madrid Agreement Protocol",
    "hague agreement": "Geneva Act 1999",
    "geneva act": "Geneva Act 1999",
    "gratk": "WIPO Treaty on Genetic Resources and Associated Traditional Knowledge",
    "genetic resources and associated traditional knowledge": "WIPO Treaty on Genetic Resources and Associated Traditional Knowledge",
    "dshea": "Dietary Supplement Health And Education Act 1994",
    "dietary supplement health": "Dietary Supplement Health And Education Act 1994",
    # Hindi
    "पेटेंट अधिनियम": "Patents Act 1970",
    "जैव विविधता": "Biological Diversity Act",
    "जैविक विविधता": "Biological Diversity Act",
    "भौगोलिक संकेत": "Geographical Indications Of Goods Act 1999",
    "औषधि और प्रसाधन": "Drugs And Cosmetics Act 1940",
    "जादुई उपचार": "Drugs And Magic Remedies Act 1954",
}


def mentioned_acts(query: str) -> set[str]:
    q = (query or "").lower()
    return {act for alias, act in _ACT_ALIASES.items() if re.search(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", q)}


def _scope_doc_ids(jurisdiction: str, domains: Optional[list[str]], formulation_category: Optional[str]) -> set[str]:
    folders: set[str] = set()
    for d in domains or []:
        folders |= _DOMAIN_FOLDERS.get(jurisdiction, {}).get(d, set())
    if jurisdiction == "national" and formulation_category in _CATEGORY_FOLDERS and "regulatory" in (domains or []):
        folders |= _CATEGORY_FOLDERS[formulation_category]
    if not folders:
        return set()
    return {
        doc_id for doc_id, e in _load_registry().items()
        if e.get("jurisdiction") == jurisdiction and _corpus_folder(e) in folders
    }


# ── Lexical (BM25) index, built lazily per jurisdiction ───────────────────────

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)
_BM25_STOP = frozenset(
    "the of and or to a an in on for by is are be any such as with which that this under from what does do "
    "how can i my we our it its shall may".split()
)


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall((text or "").lower()) if t not in _BM25_STOP]


class _BM25:
    def __init__(self, ids: list[str], docs: list[str], metas: list[dict], k1: float = 1.5, b: float = 0.75):
        self.ids, self.docs, self.metas = ids, docs, metas
        self.k1, self.b = k1, b
        self.tfs = [collections.Counter(_tokenize(d)) for d in docs]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avglen = (sum(self.lens) / len(self.lens)) if self.lens else 1.0
        df = collections.Counter(t for tf in self.tfs for t in tf)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def top(self, query: str, n: int, allowed: Optional[set[str]] = None) -> list[int]:
        q = [t for t in _tokenize(query) if t in self.idf]
        if not q:
            return []
        scores = []
        for i, tf in enumerate(self.tfs):
            if allowed is not None and self.metas[i].get("document_id") not in allowed:
                continue
            s = 0.0
            norm = self.k1 * (1 - self.b + self.b * self.lens[i] / self.avglen)
            for t in q:
                f = tf.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + norm)
            if s > 0:
                scores.append((s, i))
        scores.sort(reverse=True)
        return [i for _, i in scores[:n]]


_bm25: dict[str, _BM25] = {}
_bm25_lock = _threading.Lock()


def _get_bm25(jurisdiction: str, collection: Chroma) -> _BM25:
    if jurisdiction not in _bm25:
        with _bm25_lock:
            if jurisdiction not in _bm25:
                got = collection._collection.get(where={"is_latest_consolidated": True}, include=["documents", "metadatas"])
                _bm25[jurisdiction] = _BM25(got["ids"], got["documents"] or [], got["metadatas"] or [])
    return _bm25[jurisdiction]


# ── Section / article anchors ─────────────────────────────────────────────────

_REF_RE = re.compile(r"(?:section|sec\.|article|art\.|rule|धारा|अनुच्छेद)\s*([0-9]+[a-z]?(?:-[a-z])?)\s*(?:\(\s*([0-9a-z]+)\s*\))?", re.IGNORECASE)


def _query_refs(query: str) -> list[tuple[str, Optional[str]]]:
    return [(m.group(1).lower().replace("-", ""), (m.group(2) or "").lower() or None) for m in _REF_RE.finditer(query or "")]


def _label_base(label: str) -> Optional[str]:
    m = re.search(r"(?:section|article|rule|regulation)\s+([0-9]+[a-z]?)", label or "", re.IGNORECASE)
    if m:
        return m.group(1).lower()
    m = re.match(r"^\s*([0-9]+[a-z]?)\b", label or "")
    return m.group(1).lower() if m else None


def _anchor_score(meta: dict, content: str, refs: list[tuple[str, Optional[str]]], acts: set[str]) -> float:
    """1.0 for act+section+clause match, 0.6 for act+section, 0 otherwise."""
    if not refs:
        return 0.0
    if acts and meta.get("act_name") not in acts:
        return 0.0
    base = _label_base(meta.get("section_or_article", ""))
    best = 0.0
    for num, clause in refs:
        if base != num:
            continue
        if clause and re.search(rf"\(\s*{re.escape(clause)}\s*\)", content or "", re.IGNORECASE):
            return 1.0
        best = max(best, 0.6)
    return best


# ── Optional cross-encoder reranker ───────────────────────────────────────────

RERANKER_MODEL: str = os.getenv("RERANKER_MODEL", "")
_reranker = None


def _rerank_scores(query: str, texts: list[str]) -> Optional[list[float]]:
    global _reranker
    if not RERANKER_MODEL:
        return None
    try:
        if _reranker is None:
            from sentence_transformers import CrossEncoder
            _reranker = CrossEncoder(RERANKER_MODEL, max_length=512)
        return [float(s) for s in _reranker.predict([(query, t) for t in texts])]
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning("Reranker unavailable (%s); keeping fused order.", e)
        return None


# ── Core retrieval ─────────────────────────────────────────────────────────────

RRF_K = 60
CANDIDATES = int(os.getenv("RETRIEVAL_CANDIDATES", "30"))


def retrieve(
    query: str,
    jurisdiction: str,                     # "national" | "international"
    formulation_category: Optional[str] = None,
    domains: Optional[list[str]] = None,
    k: int = DEFAULT_K,
) -> list[dict]:
    """
    Hybrid retrieval over the jurisdiction's current collection.

    Four ranked lists are fused with reciprocal-rank fusion:
      dense (whole collection), dense (in-scope documents), BM25 (whole), BM25 (in-scope).
    "In scope" = documents whose corpus folder matches the task's domains, or acts
    named in the query. Scope is a boost, never a hard filter, so a mislabelled
    domain from the supervisor can't hide the right statute. Chunks matching a
    requested section/article number of a named act are pinned to the top.

    Every returned chunk carries its true cosine similarity to the query, which
    the evidence gate (is_sufficient_coverage) uses.
    """
    if jurisdiction not in {"national", "international"}:
        raise ValueError(f"Jurisdiction must be 'national' or 'international', got: {jurisdiction}")

    collection = _get_national() if jurisdiction == "national" else _get_international()
    raw = collection._collection
    q_emb = collection._embedding_function.embed_query(query)

    acts = mentioned_acts(query)
    registry = _load_registry()
    scope = _scope_doc_ids(jurisdiction, domains, formulation_category)
    named_scope = {d for d, e in registry.items() if e.get("act_name") in acts and e.get("jurisdiction") == jurisdiction}
    preferred = named_scope or scope

    cand: dict[str, dict] = {}     # chunk_id -> {"doc", "meta", "rrf"}

    def add_list(ids, docs, metas, weight=1.0):
        for rank, (cid, doc, meta) in enumerate(zip(ids, docs, metas)):
            c = cand.setdefault(cid, {"doc": doc, "meta": meta or {}, "rrf": 0.0})
            c["rrf"] += weight / (RRF_K + rank + 1)

    latest = {"is_latest_consolidated": True}
    res = raw.query(query_embeddings=[q_emb], n_results=CANDIDATES, where=latest, include=["documents", "metadatas"])
    add_list(res["ids"][0], res["documents"][0], res["metadatas"][0])
    if preferred:
        where = {"$and": [latest, {"document_id": {"$in": sorted(preferred)}}]}
        res = raw.query(query_embeddings=[q_emb], n_results=CANDIDATES, where=where, include=["documents", "metadatas"])
        add_list(res["ids"][0], res["documents"][0], res["metadatas"][0], weight=1.5 if named_scope else 1.0)

    bm25 = _get_bm25(jurisdiction, collection)
    lexical = [(None, 1.0)]
    if preferred:
        lexical.append((preferred, 1.5 if named_scope else 1.0))
    for allowed, weight in lexical:
        idx = bm25.top(query, CANDIDATES, allowed)
        add_list([bm25.ids[i] for i in idx], [bm25.docs[i] for i in idx], [bm25.metas[i] for i in idx], weight)

    if not cand:
        return []

    refs = _query_refs(query)
    for cid, c in cand.items():
        c["anchor"] = _anchor_score(c["meta"], c["doc"], refs, acts)

    # True cosine similarity for every candidate (lexical-only hits included).
    ids = list(cand)
    got = raw.get(ids=ids, include=["embeddings"])
    emb_by_id = dict(zip(got["ids"], got["embeddings"]))
    q = np.asarray(q_emb, dtype=np.float32)
    for cid in ids:
        e = emb_by_id.get(cid)
        cand[cid]["sim"] = float(np.dot(q, np.asarray(e, dtype=np.float32))) if e is not None else 0.0

    ranked = sorted(ids, key=lambda cid: (cand[cid]["anchor"], cand[cid]["rrf"]), reverse=True)

    pool = ranked[: max(k * 2, 16)]
    scores = _rerank_scores(query, [cand[cid]["doc"] for cid in pool])
    if scores is not None:
        order = sorted(range(len(pool)), key=lambda i: (cand[pool[i]]["anchor"], scores[i]), reverse=True)
        pool = [pool[i] for i in order]

    chunks: list[dict] = []
    for cid in pool[:k]:
        c = cand[cid]
        chunk = _chunk_from_get(c["meta"], c["doc"])
        chunk["chunk_id"] = chunk["chunk_id"] or cid
        chunk["similarity"] = round(max(0.0, min(1.0, c["sim"])), 4)
        chunk["source"] = "hybrid"
        chunk["anchor"] = c["anchor"]
        if not chunk["metadata"].get("jurisdiction"):
            chunk["metadata"]["jurisdiction"] = jurisdiction
        chunks.append(chunk)
    return chunks


# ── Abstention logic ───────────────────────────────────────────────────────────

def is_sufficient_coverage(chunks: list[dict], task_question: str = "") -> tuple[bool, str]:
    """
    Evaluate whether retrieval coverage is sufficient to generate a safe answer.

    Gate semantics: "we have at least one chunk that clearly answers this."
    Uses a relative gate: top-1 >= SIMILARITY_FLOOR AND
                          top-1 - median(pool) >= SCORE_MARGIN.

    Section-anchor matching downgrades confidence (adds a note to the reason)
    rather than hard-abstaining when semantic score is strong.

    Keyword-only chunks (similarity=None) never count toward sufficiency.

    Returns (sufficient: bool, reason: str).
    """
    if not chunks:
        return False, "No chunks retrieved from the corpus."

    # Only vector chunks count toward the gate
    vector_chunks = [c for c in chunks if c.get("source") != "keyword" and c.get("similarity") is not None]
    if not vector_chunks:
        return False, "Only keyword fallback results were found; no semantic match available."

    similarities = [c["similarity"] for c in vector_chunks]
    top1 = max(similarities)
    import statistics
    pool_median = statistics.median(similarities)
    margin = top1 - pool_median

    if top1 < SIMILARITY_FLOOR:
        return False, (
            f"Corpus coverage insufficient: best match similarity is {top1:.3f}, "
            f"below the minimum floor of {SIMILARITY_FLOOR}. "
            "The corpus may not contain this topic — please consult a qualified IP attorney."
        )

    # Margin bypass: with properly normalized cosine vectors, a top-1 similarity
    # >= HIGH_CONFIDENCE_FLOOR is strong evidence on its own — the spread check
    # is less meaningful when the corpus is dense around a single section.
    if top1 >= HIGH_CONFIDENCE_FLOOR:
        # High-confidence hit — margin check not required
        pass
    elif margin < SCORE_MARGIN:
        return False, (
            f"Retrieval signal is weak: top-1 similarity {top1:.3f} only "
            f"{margin:.3f} above pool median ({pool_median:.3f}); "
            f"need margin >= {SCORE_MARGIN} or top-1 >= {HIGH_CONFIDENCE_FLOOR}. "
            "Results may not be specific enough."
        )

    # Section anchor: note if requested section not clearly matched, but don't abstain
    anchor_note = ""
    anchored = _has_section_anchor(vector_chunks, task_question)
    if re.search(r'section\s+[0-9]', task_question, re.IGNORECASE) and not anchored:
        anchor_note = " (Note: requested section not found as a direct metadata match; answer drawn from semantically similar provisions.)"

    relevant_chunks = [c for c in vector_chunks if c["similarity"] >= SIMILARITY_FLOOR]

    # Task-specific sufficiency (e.g., if task requires case law)
    
    if "case law" in task_question.lower() or "cases" in task_question.lower() or "judgment" in task_question.lower():
        has_case_law = any(
            "case" in c.get("metadata", {}).get("source_type", "").lower() or 
            "judgment" in c.get("metadata", {}).get("source_type", "").lower() or
            "case" in c.get("metadata", {}).get("act_name", "").lower()
            for c in relevant_chunks
        )
        if not has_case_law:
            return False, "Task requires case law, but no case law was found in the retrieved evidence."

    # Exact Section match enforcement: downgrade confidence instead of abstaining
    section_matches = re.findall(r"section\s+([0-9a-zA-Z\(\)]+)", task_question, re.IGNORECASE)
    if section_matches:
        for sec in section_matches:
            has_exact = False
            sec_lower = sec.lower()
            sec_base = sec_lower.split('(')[0] if '(' in sec_lower else sec_lower
            clause = sec_lower[len(sec_base):] # e.g., "(p)"
            
            for c in relevant_chunks:
                meta_sec = c.get("metadata", {}).get("section_or_article", "").lower()
                content = c.get("content", "").lower()
                
                meta_base, meta_clause = _parse_section_ref(meta_sec)
                
                if meta_base == sec_base:
                    if not clause:
                        has_exact = True
                        break
                    
                    # If clause requested, check content or metadata
                    clause_variants = [
                        clause, 
                        clause.replace("(", " ("), 
                        f"clause {clause}", 
                        f"clause {clause.replace('(', '').replace(')', '')}"
                    ]
                    if meta_clause == clause.strip("()") or any(v in content for v in clause_variants):
                        has_exact = True
                        break
                    
            if not has_exact:
                anchor_note += f" (Note: requested Section {sec} was not definitively found, relying on semantic matches.)"
                
    if anchor_note:
        return True, anchor_note

    return True, ""


# ── Registry lookup (for /verify-act and /pdf endpoints) ──────────────────────

def lookup_document(document_id: str) -> Optional[dict]:
    """
    Look up a document_id in registry.json.
    Returns the registry entry dict (which contains source_pdf_path internally)
    or None if not found.

    Called by the backend only — source_pdf_path is never forwarded to the frontend.
    """
    if not os.path.exists(REGISTRY_PATH):
        return None
    try:
        with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
            registry = json.load(f)
        return registry.get(document_id)
    except Exception:
        return None


def lookup_by_act_name(act_name: str, jurisdiction: str) -> Optional[tuple[str, dict]]:
    """
    Search registry by (act_name, jurisdiction).
    Returns (document_id, entry) or None.
    Useful when the frontend has a human-readable act name rather than a document_id.
    """
    if not os.path.exists(REGISTRY_PATH):
        return None
    try:
        with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
            registry = json.load(f)
        for doc_id, entry in registry.items():
            if (
                entry.get("act_name", "").lower() == act_name.lower()
                and entry.get("jurisdiction", "") == jurisdiction
            ):
                return doc_id, entry
    except Exception:
        return None
    return None
