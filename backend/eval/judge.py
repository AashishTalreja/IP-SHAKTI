"""
LLM-as-judge scoring for e2e_eval.py output, using Gemini (a different model
family from the Groq generator, to avoid self-preference bias).

Each answer is scored 1-5 on:
  correctness   — agreement with the reference answer's key legal points
  faithfulness  — legal claims are supported by the retrieved corpus evidence
                  (claims explicitly labelled unverified are not penalised)

Writes <input>.judged.jsonl; resumable like e2e_eval.py.

    python eval/judge.py eval/results/e2e_improved.jsonl
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

import httpx
from dotenv import load_dotenv

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, "..", ".env"))
JUDGE_MODEL = os.getenv("JUDGE_MODEL", "gemini-3.5-flash")
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

PROMPT = """You are a strict evaluator of a legal research assistant for Indian and international IP and AYUSH regulatory law.

QUESTION:
{query}

REFERENCE ANSWER (key legal points a correct answer must convey):
{reference}

RETRIEVED CORPUS EVIDENCE given to the assistant:
{evidence}

ASSISTANT ANSWER:
{answer}

Score two things, each an integer 1-5:

correctness: Does the answer convey the reference's key legal points accurately?
  5 = all key points, no legal errors; 4 = main point right, minor omission; 3 = partly right or vague;
  2 = mostly missing or one significant legal error; 1 = wrong, refuses, or doesn't answer.
  Wording, extra correct detail and citation style do not matter.

faithfulness: Are the answer's legal claims supported by the RETRIEVED CORPUS EVIDENCE?
  5 = every substantive legal claim is supported by the evidence or explicitly labelled unverified/general knowledge;
  3 = some unsupported claims presented as fact; 1 = mostly unsupported or contradicts the evidence.
  If there is no evidence and the answer is clearly labelled UNVERIFIED, score 5 unless it states things as corpus-verified.

Return JSON only: {{"correctness": <1-5>, "faithfulness": <1-5>, "rationale": "<one sentence>"}}"""


class DailyQuotaExhausted(Exception):
    pass


def judge_one(row: dict, ref: str, key: str) -> dict:
    answer = "\n\n".join(x for x in (row.get("national_answer"), row.get("international_answer")) if x) or "(no answer)"
    if row.get("abstain") and row.get("abstain_reason"):
        answer += f"\n\n[System abstained: {row['abstain_reason']}]"
    evidence = "\n\n".join(f"[{e['act_name']} | {e['section']}]\n{e['content']}" for e in row.get("evidence", [])) or "(none)"
    body = {
        "contents": [{"parts": [{"text": PROMPT.format(query=row["query"], reference=ref, evidence=evidence[:12000], answer=answer[:6000])}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    err = ""
    for attempt in range(6):
        try:
            r = httpx.post(API.format(model=JUDGE_MODEL, key=key), json=body, timeout=180)
            if r.status_code == 429:
                err = r.text[:300]
                if "PerDay" in r.text or "per day" in r.text.lower():
                    raise DailyQuotaExhausted(err)
                m = re.search(r'"retryDelay":\s*"(\d+)', r.text)
                time.sleep(int(m.group(1)) + 2 if m else 20 * (attempt + 1))
                continue
            if r.status_code >= 500:
                err = f"HTTP {r.status_code}"
                time.sleep(15 * (attempt + 1))
                continue
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][-1]["text"]
            out = json.loads(text[text.find("{"): text.rfind("}") + 1])
            return {"correctness": int(out["correctness"]), "faithfulness": int(out["faithfulness"]),
                    "rationale": str(out.get("rationale", ""))[:300], "judge_model": JUDGE_MODEL}
        except (httpx.HTTPError, KeyError, ValueError, json.JSONDecodeError) as e:
            err = str(e)
            time.sleep(5 * (attempt + 1))
    return {"correctness": None, "faithfulness": None, "rationale": f"judge failed: {err[:200]}", "judge_model": JUDGE_MODEL}


def main():
    src = os.path.abspath(sys.argv[1])
    dst = src.replace(".jsonl", ".judged.jsonl")
    key = os.environ["GEMINI_API_KEY"]
    golden = {q["id"]: q for q in json.load(open(os.path.join(HERE, "golden_set.json"), encoding="utf-8"))}
    done = set()
    if os.path.exists(dst):
        done = {json.loads(l)["id"] for l in open(dst, encoding="utf-8") if l.strip()}
    rows = [json.loads(l) for l in open(src, encoding="utf-8") if l.strip()]
    for row in rows:
        if row["id"] in done or row.get("error"):
            continue
        try:
            scores = judge_one(row, golden[row["id"]]["reference_answer"], key)
        except DailyQuotaExhausted:
            print("Gemini daily quota exhausted - stopping; re-run later to resume.", flush=True)
            return
        with open(dst, "a", encoding="utf-8") as f:
            f.write(json.dumps({"id": row["id"], **scores}, ensure_ascii=False) + "\n")
        print(row["id"], scores["correctness"], scores["faithfulness"], scores["rationale"][:90], flush=True)
        time.sleep(float(os.getenv("JUDGE_DELAY_S", "6")))  # stay under the free-tier requests/minute


if __name__ == "__main__":
    main()
