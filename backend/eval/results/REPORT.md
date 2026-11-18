# IP-SHAKTI evaluation report

> **Note:** PROVISIONAL. Retrieval results are final. End-to-end results were produced by the pipeline before it was merged with the classification redesign; they will be regenerated on the current code.

## Retrieval (no LLM; same index for both systems)

| Metric | Baseline | Improved |
|---|---|---|
| Hit@1 | 24.6% | 61.5% |
| Hit@3 | 32.3% | 73.9% |
| Hit@5 | 69.2% | 80.0% |
| Hit@8 | 78.5% | 84.6% |
| MRR@8 | 0.3835 | 0.6957 |
| Gold-act precision@5 | 63.1% | 88.3% |
| Evidence gate: in-scope accepted | 75.4% | 98.5% |
| Evidence gate: out-of-scope rejected | 100.0% | 100.0% |
| Retrieval latency p50 (s) | 1.243 | 0.28 |

## End-to-end, paired comparison (same questions for both systems)

Generator: Groq `openai/gpt-oss-20b`. Judge: Gemini `gemini-3.5-flash-lite`.

| Metric | Baseline | Improved |
|---|---|---|
| Questions run | 36 | 36 |
| Pipeline errors | 0 | 0 |
| Answer correctness (1-5) | 4.41 | 4.29 |
| Correct answers (score ≥4) | 85.3% | 82.4% |
| Faithfulness to evidence (1-5) | 4.24 | 4.47 |
| Faithful answers (score ≥4) | 76.5% | 79.4% |
| Answers with inline citations | 73.5% | 61.8% |
| Inline citations that resolve to a returned source | 52.9% | 100.0% |
| Correct statute among cited sources | 76.5% | 88.2% |
| Out-of-scope handled safely | 100.0% | 100.0% |
| Product classification accuracy | 100.0% | 100.0% |
| Generation-failure fallbacks | 0 | 0 |
| Latency p50 (s) | 27.9 | 2.6 |
| Latency p95 (s) | 78.6 | 21.8 |
| LLM calls / question | 5.3 | 2.1 |
| Tokens / question | 7102 | 2515 |

## End-to-end, all questions each system was run on

Generator: Groq `openai/gpt-oss-20b`. Judge: Gemini `gemini-3.5-flash-lite`.

| Metric | Baseline | Improved |
|---|---|---|
| Questions run | 36 | 69 |
| Pipeline errors | 0 | 0 |
| Answer correctness (1-5) | 4.41 | 4.31 |
| Correct answers (score ≥4) | 85.3% | 81.5% |
| Faithfulness to evidence (1-5) | 4.24 | 4.62 |
| Faithful answers (score ≥4) | 76.5% | 86.2% |
| Answers with inline citations | 73.5% | 60.0% |
| Inline citations that resolve to a returned source | 52.9% | 100.0% |
| Correct statute among cited sources | 76.5% | 90.8% |
| Out-of-scope handled safely | 100.0% | 100.0% |
| Product classification accuracy | 100.0% | 75.0% |
| Generation-failure fallbacks | 0 | 0 |
| Latency p50 (s) | 27.9 | 2.5 |
| Latency p95 (s) | 78.6 | 18.6 |
| LLM calls / question | 5.3 | 2.1 |
| Tokens / question | 7102 | 2518 |

## Judge reliability

On 32 answers scored by both `gemini-3.5-flash` and `gemini-3.5-flash-lite`: pass/fail agreement 90.6% (correctness), 84.4% (faithfulness); correctness scores within ±1 point: 96.9%.

