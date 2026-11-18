"""
End-to-end benchmark: runs every golden question through the full LangGraph
pipeline of a backend and records answers, citations, latency, LLM calls and
token usage. Judging is a separate step (judge.py), so a judge outage never
forces the expensive pipeline run to be repeated.

The runner plays the user in multi-turn flows exactly like main.py does:
  * gate questions are answered according to the question's expected product
    category (an "oracle" user), and
  * the "Is this classification correct?" confirmation is answered "yes".

Results are appended to a JSONL file one question at a time; re-running skips
questions already recorded, so a run interrupted by quota limits can resume.

    python eval/e2e_eval.py --backend .          --out eval/results/e2e_improved.jsonl
    python eval/e2e_eval.py --backend <old_copy> --out eval/results/e2e_baseline.jsonl
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))

# Gate order in services/classifier.py: answering "yes" at index i resolves to CATEGORY_ORDER[i].
CATEGORY_ORDER = ["cosmetic", "ayurveda_aahar", "classical", "phytopharmaceutical", "proprietary"]
TPM_BUDGET = int(os.getenv("EVAL_TPM_BUDGET", "7000"))
MAX_TURNS = 8


class Usage:
    """Counts LLM calls and tokens by wrapping ChatGroq._generate (thread-safe)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.calls = 0
        self.tokens = 0
        self.errors = collections.Counter()

    def install(self):
        from langchain_groq import ChatGroq
        original = ChatGroq._generate
        usage = self

        def wrapped(self_, *args, **kwargs):
            try:
                result = original(self_, *args, **kwargs)
            except Exception as e:
                with usage.lock:
                    usage.errors["429" if "429" in str(e) else type(e).__name__] += 1
                raise
            tok = 0
            try:
                tok = (result.llm_output or {}).get("token_usage", {}).get("total_tokens", 0)
                if not tok:
                    um = result.generations[0].message.usage_metadata or {}
                    tok = um.get("total_tokens", 0)
            except Exception:
                pass
            with usage.lock:
                usage.calls += 1
                usage.tokens += tok
            return result

        ChatGroq._generate = wrapped

    def snapshot(self):
        with self.lock:
            return self.calls, self.tokens, dict(self.errors)


def oracle_gate_answer(question_index: int, expected: str | None) -> str:
    if expected in CATEGORY_ORDER:
        return "yes" if question_index == CATEGORY_ORDER.index(expected) else "no"
    return "no"


def run_question(q: dict, graph, session_store) -> dict:
    sid, _ = session_store.create_session(jurisdiction_mode=q["mode"], language=q["language"])
    state = session_store.reset_for_new_query(sid, raw_query=q["query"], jurisdiction_mode=q["mode"], language=q["language"])
    turns = []
    t0 = time.time()
    result = state
    for _ in range(MAX_TURNS):
        state["start_time"] = time.time()
        result = graph.invoke(state)
        cat = result.get("formulation_category")
        if result.get("pending_clarification"):
            idx = len(result.get("formulation_answers") or [])
            ans = oracle_gate_answer(idx, q.get("expected_category"))
            turns.append({"question": result["pending_clarification"], "answer": ans})
            state = dict(result)
            state["formulation_answers"] = list(state.get("formulation_answers") or []) + [ans]
            state["clarification_history"] = list(state.get("clarification_history") or []) + [turns[-1]]
            state["pending_clarification"] = None
            continue
        if cat and cat not in ("classification_failed", "informational") and not result.get("classification_confirmed"):
            # main.py asks "Is this correct?"; the oracle confirms.
            turns.append({"question": f"confirm:{cat}", "answer": "yes"})
            state = dict(result)
            state["classification_confirmed"] = True
            continue
        break
    latency = time.time() - t0

    def answer_text(a):
        if not a:
            return None
        return a.get("answer") if isinstance(a, dict) else str(a)

    evidence = []
    for t in result.get("task_results") or []:
        if t.get("sufficient"):
            for c in (t.get("retrieved_chunks") or [])[:5]:
                evidence.append({
                    "jurisdiction": t.get("jurisdiction"),
                    "act_name": c.get("metadata", {}).get("act_name"),
                    "section": c.get("metadata", {}).get("section_or_article"),
                    "content": (c.get("content") or "")[:900],
                })

    def cites(key):
        return [{k: c.get(k) for k in ("index", "act_id", "act_name", "section_or_article", "page_start", "cited")}
                for c in result.get(key) or []]

    return {
        "id": q["id"],
        "category": q["category"],
        "query": q["query"],
        "mode": q["mode"],
        "turns": turns,
        "formulation_category": result.get("formulation_category"),
        "overall_status": result.get("overall_status"),
        "abstain": bool(result.get("abstain")),
        "abstain_reason": result.get("abstain_reason"),
        "national_answer": answer_text(result.get("national_answer")),
        "international_answer": answer_text(result.get("international_answer")),
        "follow_ups": [x for a in (result.get("national_answer"), result.get("international_answer"))
                       if isinstance(a, dict) for x in (a.get("follow_up_questions") or [])],
        "national_citations": cites("national_citations"),
        "international_citations": cites("international_citations"),
        "evidence": evidence[:12],
        "connector_used": bool(result.get("connector_used")),
        "latency_s": round(latency, 2),
        "graph_llm_calls": result.get("llm_calls_made"),
        "trace_tail": (result.get("execution_trace") or [])[-6:],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", help="comma-separated question ids")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()

    golden = json.load(open(os.path.join(HERE, "golden_set.json"), encoding="utf-8"))
    if args.ids:
        wanted = args.ids.split(",")
        golden = [q for q in golden if q["id"] in wanted]
    out_path = os.path.abspath(args.out)
    done = set()
    if os.path.exists(out_path):
        done = {json.loads(line)["id"] for line in open(out_path, encoding="utf-8") if line.strip()}
    todo = [q for q in golden if q["id"] not in done][: args.limit]
    print(f"{len(done)} already recorded, running {len(todo)}", flush=True)

    backend = os.path.abspath(args.backend)
    os.chdir(backend)
    sys.path.insert(0, backend)
    from dotenv import load_dotenv
    load_dotenv()
    usage = Usage()
    usage.install()
    from graph.graph import graph  # noqa: E402
    from services import session_store  # noqa: E402
    from services import query_log  # noqa: E402
    query_log.init_db()  # normally done by main.py at server start

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    for q in todo:
        c0, t0, _ = usage.snapshot()
        start = time.time()
        try:
            row = run_question(q, graph, session_store)
            row["error"] = None
        except Exception as e:
            row = {"id": q["id"], "category": q["category"], "query": q["query"], "error": f"{type(e).__name__}: {e}"[:500]}
        c1, t1, errs = usage.snapshot()
        row["llm_calls"] = c1 - c0
        row["tokens"] = t1 - t0
        row["provider_errors_cumulative"] = errs
        with open(out_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        elapsed = time.time() - start
        print(f"{q['id']:9} {row.get('latency_s', '-')}s calls={row['llm_calls']} tok={row['tokens']} "
              f"status={row.get('overall_status')} err={row.get('error')}", flush=True)
        # Stay under the Groq tokens-per-minute budget before the next question.
        wait = row["tokens"] / TPM_BUDGET * 60 - elapsed
        if wait > 0:
            time.sleep(min(wait, 120))


if __name__ == "__main__":
    main()
