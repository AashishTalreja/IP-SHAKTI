"""
Retrieval benchmark over eval/golden_set.json (no LLM calls).

A retrieved chunk is RELEVANT when it comes from one of the question's gold acts
AND contains one of its gold phrases (verbatim statute text, checked by
verify_golden.py). Reports Hit@k, MRR@k, act-level precision@5, and how the
evidence gate (is_sufficient_coverage) behaves for in-scope vs out-of-scope queries.

Usage (run with the backend venv; COLLECTION_SUFFIX must point at the index):
    python eval/retrieval_eval.py --backend .            --out eval/results/retrieval_improved.json
    python eval/retrieval_eval.py --backend <old_copy>   --out eval/results/retrieval_baseline.json
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from verify_golden import norm  # noqa: E402

K = 8

_DOMAIN_OF_FOLDER = {
    "national": {"patents": "patent", "trademarks": "patent", "copyright": "patent",
                 "biodiversity": "biodiversity", "ayush": "regulatory", "food_fssai": "regulatory", "general": "regulatory"},
    "international": {"patents": "international_ip", "trademarks": "international_ip", "wipo": "international_ip",
                      "wto": "international_ip", "biodiversity": "biodiversity", "food": "regulatory"},
}


def gold_domains(q: dict, registry: dict) -> list[str]:
    """The domains a correct supervisor would assign: derived from the gold acts' corpus folders."""
    out = set()
    for e in registry.values():
        if e["act_name"] in q["gold_acts"] and e["jurisdiction"] == q["mode"]:
            folder = e["source_pdf_path"].split("/")[2]
            out.add(_DOMAIN_OF_FOLDER[q["mode"]].get(folder, "general"))
    return sorted(out) or ["general"]


def is_relevant(chunk: dict, q: dict) -> bool:
    if chunk.get("metadata", {}).get("act_name") not in q["gold_acts"]:
        return False
    text = norm(chunk.get("content", ""))
    return any(norm(p) in text for p in q["gold_phrases"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-domains", action="store_true", help="Pass no domain hints (raw query only).")
    args = ap.parse_args()

    backend = os.path.abspath(args.backend)
    golden = json.load(open(os.path.join(HERE, "golden_set.json"), encoding="utf-8"))
    out_path = os.path.abspath(args.out)
    os.chdir(backend)
    sys.path.insert(0, backend)
    from dotenv import load_dotenv
    load_dotenv()
    from services import retriever  # noqa: E402

    registry = json.load(open(os.path.join(HERE, "..", "registry.json"), encoding="utf-8"))
    rows = []
    for q in golden:
        domains = [] if args.no_domains or not q["gold_acts"] else gold_domains(q, registry)
        t0 = time.time()
        chunks = retriever.retrieve(q["query"], jurisdiction=q["mode"], domains=domains, k=K)
        latency = time.time() - t0
        sufficient, _ = retriever.is_sufficient_coverage(chunks, q["query"])
        rel = [is_relevant(c, q) for c in chunks]
        first = next((i + 1 for i, r in enumerate(rel) if r), None)
        sims = [c["similarity"] for c in chunks if c.get("similarity") is not None]
        rows.append({
            "id": q["id"], "category": q["category"], "query": q["query"], "domains": domains,
            "first_relevant_rank": first,
            "gold_act_in_top5": sum(1 for c in chunks[:5] if c["metadata"].get("act_name") in q["gold_acts"]),
            "top1_similarity": max(sims) if sims else None,
            "gate_sufficient": sufficient,
            "latency_s": round(latency, 3),
            "top3": [f"{c['metadata'].get('act_name')} | {c['metadata'].get('section_or_article', '')[:50]}" for c in chunks[:3]],
        })
        print(f"{q['id']:9} rank={first} sim={rows[-1]['top1_similarity']} gate={sufficient} {latency:.2f}s", flush=True)

    scored = [r for r in rows if r["category"] != "out_of_scope"]
    oos = [r for r in rows if r["category"] == "out_of_scope"]

    def hit(n):
        return round(sum(1 for r in scored if r["first_relevant_rank"] and r["first_relevant_rank"] <= n) / len(scored), 4)

    summary = {
        "n_scored": len(scored),
        "hit@1": hit(1), "hit@3": hit(3), "hit@5": hit(5), f"hit@{K}": hit(K),
        f"mrr@{K}": round(sum(1 / r["first_relevant_rank"] for r in scored if r["first_relevant_rank"]) / len(scored), 4),
        "act_precision@5": round(sum(r["gold_act_in_top5"] for r in scored) / (5 * len(scored)), 4),
        "gate_pass_rate_in_scope": round(sum(r["gate_sufficient"] for r in scored) / len(scored), 4),
        "gate_reject_rate_out_of_scope": round(sum(not r["gate_sufficient"] for r in oos) / len(oos), 4) if oos else None,
        "latency_p50_s": round(statistics.median(r["latency_s"] for r in rows), 3),
        "by_category": {},
    }
    for cat in sorted({r["category"] for r in scored}):
        rs = [r for r in scored if r["category"] == cat]
        summary["by_category"][cat] = {
            "n": len(rs),
            "hit@5": round(sum(1 for r in rs if r["first_relevant_rank"] and r["first_relevant_rank"] <= 5) / len(rs), 4),
            "mrr": round(sum(1 / r["first_relevant_rank"] for r in rs if r["first_relevant_rank"]) / len(rs), 4),
        }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    json.dump({"system": os.path.splitext(os.path.basename(out_path))[0].replace("retrieval_", ""), "summary": summary, "rows": rows}, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
