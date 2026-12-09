# Evaluation

This is the measurement harness for retrieval and for the offline answerer. It is not a leaderboard and it does not call a hosted model unless you add one yourself.

## What is measured

The corpus is 20 truncated English Wikipedia articles about US and comparative employment law, snapshotted on 2026-12-09. The text is CC BY-SA 4.0. See [corpus/SOURCES.md](corpus/SOURCES.md). Articles are cut after a few sections, so a fact that lives later in the full article is out of scope on purpose.

`questions.jsonl` has 50 questions: 40 answerable and 10 unanswerable. Eight are `dev` and 42 are `test`. Dev exists so a later cutoff can be chosen without touching test. The numbers in the README are the **test** split. No hyperparameter (BM25 `k1`/`b`, RRF `k`, candidate pool, the 8-character missing-term rule, the 0.70 cosine cutoff) was fit on dev or on test. The default reranker was chosen after seeing the test table. That is disclosed in the README, not hidden by a second split.

A retrieved chunk is relevant when its filename matches the question and its text contains one of the evidence strings. Evidence strings are copied from the corpus files.

| Metric | Definition | Denominator |
| --- | --- | --- |
| Recall@k | 1 if a relevant chunk is in the top k of a cutoff-free ranking | answerable questions |
| MRR | 1 / rank of the first relevant chunk, else 0 | answerable questions |
| Citation correctness | every `[file, page]` in the answer is a retrieved chunk that contains the evidence, and there is at least one citation | answerable questions the system did not abstain on |
| Lexical support | fraction of content tokens in the answer that also occur in the cited chunks | same, averaged |
| Evidence in answer | the answer contains an evidence string | same |
| Abstention accuracy | the answer is the fixed not-found sentence, or retrieval returned nothing | unanswerable questions |
| False abstain | an answerable question got the not-found sentence or no chunks | answerable questions |
| System recall@4 | recall after the 0.70 cosine gate and the rare-term rescue | answerable questions |
| LLM-judge faithfulness | not computed | — |

Lexical support is token overlap. It is not entailment. The heuristic answerer copies a sentence out of a retrieved chunk, so lexical support saturates at 1.0 even when that sentence is the wrong sentence. `evidence_in_answer` is the number that moves. An LLM judge is a separate call with a disk cache (`eval/cache.py`). The result files leave `llm_judge_faithfulness` null. Filling it in requires a provider key. This harness will not invent the score.

The 0.70 gate is the cutoff already used for BGE on the sample handbook. On lexical hash embeddings it rejects almost everything, which is recorded in `eval/results/lexical.json` and is not a claim about BGE.

## How to run

From the repository root, after `make setup`:

```bash
make eval
```

That reruns the lexical configuration and fails if test metrics differ from `eval/results/lexical.json`. CI runs the same command. No key and no model download.

```bash
make eval-bge
make eval-colbert
```

Those download `BAAI/bge-small-en-v1.5` and, for the second, `answerdotai/answerai-colbert-small-v1`. They compare to the recorded JSON with an absolute tolerance of 0.02 because ONNX scores can move slightly across machines. The files in `eval/results/` are the runs from the machine in each file's `recorded_on` field. They are not rounded by hand.

`bash scripts/reproduce.sh` installs, runs pytest, and runs the lexical gate.

## What a live judge would take

Set a provider key, set `LLM_MODE` to `openrouter`, `openai`, or `anthropic`, and set `ANTHROPIC_MODEL` if you use Anthropic. The cache in `eval/cache.py` keys a completion by model, purpose, system prompt, and user prompt. `backend/tests/test_eval.py` checks that a second call is served from disk and that cache-only mode errors on a miss. The metric command does not attach that cache to a judge, because the result file does not store answer text and this repo will not fabricate judge labels.

## Limits

- The corpus is a truncated derivative, not the full articles. Do not treat a miss as a miss against Wikipedia.
- Gold is a substring, not a human relevance grade of every overlapping chunk. A neighboring sentence on the same page can be a true citation and still fail `evidence_in_answer`.
- The answer metrics describe the heuristic quoter, not GPT-4o mini or Claude.
- Unanswerable items include two traps that share a word with the corpus (`sabbatical`, `FMLA`). Those are there so abstention can fail in public.
- Ranking recall@4 is saturated at 1.0 for dense BGE on this set. MRR, the gate, and abstention are the comparisons that still move.
