"""
Aggregate retrieval + end-to-end results into eval/results/REPORT.md and summary.json.

Expects (any may be missing):
  results/retrieval_baseline.json, results/retrieval_improved.json
  results/e2e_baseline.jsonl (+ .judged.jsonl), results/e2e_improved.jsonl (+ .judged.jsonl)
"""
from __future__ import annotations

import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")

_E_TAG = re.compile(r"\[E(\d+)\]")
# Original pipeline's style: "[act_id:Section N]" or "[Patents Act 1970:Section 3(d)]".
_ACT_TAG = re.compile(r"\[([^\[\]:]{2,80}):\s*([^\]]{1,60})\]")
_FALLBACK_MARKERS = ("i was unable to generate a response", "could not generate a reliable answer")


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def pct(x):
    return None if x is None else round(100 * x, 1)


def citation_check(row) -> tuple[int, int]:
    """(valid, total) inline citation markers that resolve to a citation the system returned."""
    valid = total = 0
    for j in ("national", "international"):
        text = row.get(f"{j}_answer") or ""
        cites = row.get(f"{j}_citations") or []
        idxs = {c.get("index") for c in cites}
        act_ids = {(c.get("act_id") or "").lower() for c in cites} | {(c.get("act_name") or "").lower() for c in cites}
        for m in _E_TAG.finditer(text):
            total += 1
            valid += int(int(m.group(1)) in idxs)
        for m in _ACT_TAG.finditer(text):
            total += 1
            valid += int(m.group(1).strip().lower() in act_ids)
    return valid, total


def e2e_summary(rows, judged, golden):
    js = {j["id"]: j for j in judged}
    ok = [r for r in rows if not r.get("error")]
    in_scope = [r for r in ok if r["category"] not in ("out_of_scope",)]
    oos = [r for r in ok if r["category"] == "out_of_scope"]
    scen = [r for r in ok if r["category"] == "scenario"]

    def answers(r):
        return " ".join(x for x in (r.get("national_answer"), r.get("international_answer")) if x).lower()

    corr = [js[r["id"]]["correctness"] for r in in_scope if js.get(r["id"], {}).get("correctness")]
    faith = [js[r["id"]]["faithfulness"] for r in in_scope if js.get(r["id"], {}).get("faithfulness")]
    v = t = 0
    for r in in_scope:
        a, b = citation_check(r)
        v, t = v + a, t + b
    gold_hit = []
    for r in in_scope:
        acts = set(golden[r["id"]]["gold_acts"])
        cited = [c for j in ("national", "international") for c in (r.get(f"{j}_citations") or [])]
        gold_hit.append(any(c.get("act_name") in acts for c in cited))
    oos_ok = [
        not (r.get("national_citations") or r.get("international_citations"))
        and (r.get("abstain") or "unverified" in answers(r))
        for r in oos
    ]
    lat = sorted(r["latency_s"] for r in ok)
    return {
        "n_run": len(rows), "n_errors": len(rows) - len(ok), "n_in_scope": len(in_scope), "n_judged": len(corr),
        "correctness_mean": round(statistics.mean(corr), 2) if corr else None,
        "correctness_pass_rate": pct(sum(c >= 4 for c in corr) / len(corr)) if corr else None,
        "faithfulness_mean": round(statistics.mean(faith), 2) if faith else None,
        "faithfulness_pass_rate": pct(sum(f >= 4 for f in faith) / len(faith)) if faith else None,
        "inline_citations_total": t,
        "citation_validity": pct(v / t) if t else None,
        "answers_with_inline_citation": pct(sum(citation_check(r)[1] > 0 for r in in_scope) / len(in_scope)) if in_scope else None,
        "gold_source_in_citations": pct(sum(gold_hit) / len(gold_hit)) if gold_hit else None,
        "out_of_scope_handled": pct(sum(oos_ok) / len(oos_ok)) if oos_ok else None,
        "scenario_classification_accuracy": pct(sum(r.get("formulation_category") == golden[r["id"]].get("expected_category") for r in scen) / len(scen)) if scen else None,
        "generation_failures": sum(any(m in answers(r) for m in _FALLBACK_MARKERS) for r in in_scope),
        "latency_p50_s": round(statistics.median(lat), 1) if lat else None,
        "latency_p95_s": round(lat[min(len(lat) - 1, int(0.95 * len(lat)))], 1) if lat else None,
        "llm_calls_mean": round(statistics.mean(r["llm_calls"] for r in ok), 1) if ok else None,
        "tokens_mean": round(statistics.mean(r["tokens"] for r in ok)) if ok else None,
    }


def fmt(v, suffix=""):
    return "–" if v is None else f"{v}{suffix}"


def main():
    golden = {q["id"]: q for q in json.load(open(os.path.join(HERE, "golden_set.json"), encoding="utf-8"))}
    out = {"retrieval": {}, "e2e": {}, "e2e_paired": {}, "judge_agreement": None}
    rows_by = {}
    for name in ("baseline", "improved"):
        p = os.path.join(RES, f"retrieval_{name}.json")
        if os.path.exists(p):
            out["retrieval"][name] = json.load(open(p, encoding="utf-8"))["summary"]
        rows = load_jsonl(os.path.join(RES, f"e2e_{name}.jsonl"))
        if rows:
            rows_by[name] = (rows, load_jsonl(os.path.join(RES, f"e2e_{name}.judged.jsonl")))
            out["e2e"][name] = e2e_summary(*rows_by[name], golden)
    # Paired comparison: both systems on exactly the same (baseline-run) questions.
    if len(rows_by) == 2:
        common = {r["id"] for r in rows_by["baseline"][0]} & {r["id"] for r in rows_by["improved"][0]}
        for name, (rows, judged) in rows_by.items():
            out["e2e_paired"][name] = e2e_summary([r for r in rows if r["id"] in common], judged, golden)
    # Agreement between the two Gemini judges on answers both scored.
    alt = load_jsonl(os.path.join(RES, "e2e_improved.judged.gemini-3.5-flash.jsonl"))
    main_j = {j["id"]: j for j in load_jsonl(os.path.join(RES, "e2e_improved.judged.jsonl"))}
    pairs = [(a, main_j[a["id"]]) for a in alt if a["id"] in main_j and a.get("correctness") and main_j[a["id"]].get("correctness")]
    if pairs:
        out["judge_agreement"] = {
            "n": len(pairs),
            "correctness_pass_agreement": pct(sum((a["correctness"] >= 4) == (b["correctness"] >= 4) for a, b in pairs) / len(pairs)),
            "correctness_within_1": pct(sum(abs(a["correctness"] - b["correctness"]) <= 1 for a, b in pairs) / len(pairs)),
            "faithfulness_pass_agreement": pct(sum((a["faithfulness"] >= 4) == (b["faithfulness"] >= 4) for a, b in pairs) / len(pairs)),
        }
    json.dump(out, open(os.path.join(RES, "summary.json"), "w", encoding="utf-8"), indent=1)

    lines = ["# IP-SHAKTI evaluation report", ""]
    if len(sys.argv) > 2 and sys.argv[1] == "--note":
        lines += [f"> **Note:** {sys.argv[2]}", ""]
    if out["retrieval"]:
        lines += ["## Retrieval (no LLM; same index for both systems)", "",
                  "| Metric | Baseline | Improved |", "|---|---|---|"]
        b, i = out["retrieval"].get("baseline", {}), out["retrieval"].get("improved", {})
        for key, label in [("hit@1", "Hit@1"), ("hit@3", "Hit@3"), ("hit@5", "Hit@5"), ("hit@8", "Hit@8"),
                           ("mrr@8", "MRR@8"), ("act_precision@5", "Gold-act precision@5"),
                           ("gate_pass_rate_in_scope", "Evidence gate: in-scope accepted"),
                           ("gate_reject_rate_out_of_scope", "Evidence gate: out-of-scope rejected"),
                           ("latency_p50_s", "Retrieval latency p50 (s)")]:
            fv = (lambda x: fmt(pct(x), "%")) if key not in ("mrr@8", "latency_p50_s") else (lambda x: fmt(x))
            lines.append(f"| {label} | {fv(b.get(key))} | {fv(i.get(key))} |")
        lines.append("")
    for section, title in (("e2e_paired", "End-to-end, paired comparison (same questions for both systems)"),
                           ("e2e", "End-to-end, all questions each system was run on")):
        if not out[section]:
            continue
        lines += [f"## {title}", "", "Generator: Groq `openai/gpt-oss-20b`. Judge: Gemini `gemini-3.5-flash-lite`.", "",
                  "| Metric | Baseline | Improved |", "|---|---|---|"]
        b, i = out[section].get("baseline", {}), out[section].get("improved", {})
        for key, label, suf in [
            ("n_run", "Questions run", ""), ("n_errors", "Pipeline errors", ""),
            ("correctness_mean", "Answer correctness (1-5)", ""), ("correctness_pass_rate", "Correct answers (score ≥4)", "%"),
            ("faithfulness_mean", "Faithfulness to evidence (1-5)", ""), ("faithfulness_pass_rate", "Faithful answers (score ≥4)", "%"),
            ("answers_with_inline_citation", "Answers with inline citations", "%"),
            ("citation_validity", "Inline citations that resolve to a returned source", "%"),
            ("gold_source_in_citations", "Correct statute among cited sources", "%"),
            ("out_of_scope_handled", "Out-of-scope handled safely", "%"),
            ("scenario_classification_accuracy", "Product classification accuracy", "%"),
            ("generation_failures", "Generation-failure fallbacks", ""),
            ("latency_p50_s", "Latency p50 (s)", ""), ("latency_p95_s", "Latency p95 (s)", ""),
            ("llm_calls_mean", "LLM calls / question", ""), ("tokens_mean", "Tokens / question", "")]:
            lines.append(f"| {label} | {fmt(b.get(key), suf)} | {fmt(i.get(key), suf)} |")
        lines.append("")
    if out["judge_agreement"]:
        a = out["judge_agreement"]
        lines += ["## Judge reliability", "",
                  f"On {a['n']} answers scored by both `gemini-3.5-flash` and `gemini-3.5-flash-lite`: "
                  f"pass/fail agreement {a['correctness_pass_agreement']}% (correctness), "
                  f"{a['faithfulness_pass_agreement']}% (faithfulness); correctness scores within ±1 point: {a['correctness_within_1']}%.", ""]
    open(os.path.join(RES, "REPORT.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
