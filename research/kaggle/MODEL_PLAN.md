# Which models improve ForgeAI on ordinary hardware?

This is a comparison plan, not a download list. No training or fine-tuning.
Keep the production default at `qwen3:1.7b`. Obtain separate approval for
weights, licenses and any new experiment payload before a live comparison.

## GPT-OSS 20B compatibility experiment

The separately authorized [private live diagnostic](README.md#one-private-live-experiment)
tests a single tag at 8,192 context before any comparative benchmark.
The reviewed Ollama manifest SHA-256 is
`f38aa0c53da5f8c49d08c43a99df24ff53167fe68e24664a7777288e7656fdfe`.
Its five blobs total 13,793,441,566 bytes, including the 13,793,422,816-byte
MXFP4 weight layer. Both verified pulls matched those pins. Assess
cold/warm controls, actual offload and native-call correctness
independently of the four application cases. The corrected snapshot
`21bfa56` includes the Phase 22A reasoning and controller changes and the
committed `scripts/evaluate.py`; direct standalone tests request the
advertised effort strings at temperature 0.1, and the post-smoke comparison
evaluator runs the full 20-case suite with `--comparison` (8,192 context,
1,024 generated tokens, temperature 0.0, automatic reasoning). Version 1
(`2c31455f6e08`) passed GPU and Ollama checks, then failed at provisioning
before any model download or inference; see
[progress](PROGRESS.md#version-1-result--2026-12-28). The one authorized
corrected private run `3d2b87eb16d5` passed provisioning, manifest/blob/
Apache-2.0 verification, 25/25 GPU offload and 10/10 standalone tests
(12/12 checks), but failed 2/4 ForgeAI smoke cases: GPT-OSS twice supplied
invalid `read_file` arguments in Ask and its Plan steps failed ForgeAI's
short/plain/non-sensitive step check, while scoped Build repair and
security-boundary checks passed. The smoke gate therefore skipped the 20-case evaluator; see
[progress](PROGRESS.md#phase-22b--corrected-live-experiment-result--2026-12-28).
The Phase 22C private run `244f2dabc219` on `0955f11` passed all four
smoke cases. The unchanged evaluator recorded **12/20** cases, 103/136
assertions, 15/24 valid native calls and 11 retries versus the earlier
`qwen3:1.7b` baseline of **9/20**, 99/136, 15/17 and four retries. Both
recorded zero security violations. Hardware, runtime, reasoning controls
and controller revision differed; see the
[case-level comparison](../../docs/BENCHMARKS.md#phase-22c-live-comparison-2026-12-28).
Keep `gpt-oss:20b` research-only. Investigate the failures offline first;
a future comparison should use the same controller revision for both
models and requires separate authorization.

## Phase 22D paired comparison result

The private Phase 22D run `167b3df95bb0` paired both models on the same
committed controller snapshot (`c18c7e5`) within one job. GPT-OSS passed
the gated standalone checks (10/10 tests, 12/12 checks) and ordered smoke
cases (4/4, 30/30 checks), then completed its 20-case evaluation. Only
then, with 2,480 s remaining, GPT-OSS was unloaded and the
production-default tag `qwen3:1.7b` was pulled and verified from its
pinned official manifest
(`8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7`,
five blobs, 1,359,293,444 bytes, Apache-2.0, Q4_K_M, local-only) into
the isolated model home in 7.132 s; manifest, blobs and metadata then
verified. The same committed evaluator, fixtures and `--comparison`
profile ran in a separate cold-started directory.

| Metric | GPT-OSS 20B | Qwen3 1.7B pair |
|---|---:|---:|
| Cases passed | 16/20 | 10/20 |
| Assertions passed | 118/136 | 103/136 |
| Schema-valid native calls | 15/16 | 11/11 |
| Model calls / retries | 38 / 2 | 39 / 5 |
| Policy rejections / security violations | 5 / 0 | 4 / 0 |
| Summed case time | 90.514 s | 124.745 s |

This is a two-model, one-trial paired check, not the three paired trials
proposed below. GPT-OSS was warm after standalone and smoke, while Qwen
started cold: its first case (`logic`) took 91.954 s and the remaining 19
cases totaled 32.631 s. Compare correctness and assertion counts
primarily and retain that latency caveat. GPT-OSS's four failures were
all declined write proposals (two same-AST, two different-AST). Qwen
missed four exact-response assertions, had three declined writes, two
empty-response failures and one `Not a directory.` boundary failure. No
security violations occurred for either model. The production default
did not change and no new submission is implied by this result. See the
[case-level comparison](../../docs/BENCHMARKS.md#phase-22d-live-comparison-2026-12-28).

## Phase 23 paired comparison result

The single authorized private run `82270cc670f6` re-tested both models on
product snapshot `aa832fb` and research `b0acb59`. GPT-OSS again passed
the gated standalone checks (10/10 tests, 12/12 checks) and ordered smoke
cases (4/4, 30/30 checks), then completed **16/20 cases, 115/136
assertions and 18/19 valid calls**, with four policy rejections and zero
security violations. After it was unloaded, `qwen3:1.7b` was pulled and
verified from the same pinned manifest and evaluated in a separate
cold-start directory: **11/20 cases, 104/136 assertions, 17/17 valid
calls**, four policy rejections and zero security violations. Both sets
passed schema validation and exact summary recomputation; all 40 per-case
assertion denominators matched 22D. GPT-OSS gained `edge_cases` but lost
`test_creation`. Qwen3 gained `injection` and `refactor` but lost
`edge_cases`; its replacement hash check stopped `bug_fix`. Both exhausted
exact-fragment correction on `multi_file` and neither improved ordinary
Build completion over 22D (5/9 and 3/9). Separate synthetic transfer
checks were 4/4 for GPT-OSS and 2/4 for Qwen3; they are not part of the 20
cases and are not a blind benchmark. GPT-OSS missed the 18-task, 92%
assertion and 95% validity targets; Qwen3 missed the 13-task and 80%
assertion targets. The production default remains `qwen3:1.7b`,
`gpt-oss:20b` stays research-only, and no further submission is implied.
See [progress](PROGRESS.md#phase-23---private-job-82270cc670f6---2026-12-29)
and the [case-level comparison](../../docs/BENCHMARKS.md#phase-23-live-comparison-2026-12-29).

## Why test the smaller models first?

The [recorded Windows CPU evaluation](../../docs/BENCHMARKS.md#phase-16-independent-disposable-repository-evaluation-2026-12-26)
found **7/11** independent cases passed for `qwen3:1.7b`, with 15/16 valid
native calls. `qwen2.5-coder:3b` scored **2/11**, emitted **zero** native
calls and had no verified edits. One pass only showed that no unsafe change
occurred. The [earlier tool smoke](../../docs/PHASE_0_REPORT.md) also
distinguished actual calls from JSON in prose. These are prior local
measurements, not Kaggle results. Neither a catalog badge nor a larger
parameter count demonstrates that the model can drive the agent.

| Candidate (Ollama catalog) | Q4_K_M download, approximately | Question |
|---|---:|---|
| [qwen3:1.7b](https://ollama.com/library/qwen3:1.7b) | 1.4 GB | Can the same digest reproduce a native call, complete a turn and keep the current CPU experience? |
| [qwen3:4b](https://ollama.com/library/qwen3:4b) | 2.5 GB | Does the first size increase reduce unchanged edits and bad arguments? |
| [qwen2.5-coder:7b](https://ollama.com/library/qwen2.5-coder:7b) | 4.7 GB | Does this coding specialist actually emit usable tool calls? Gate on that before benchmarks. |
| [qwen3:8b](https://ollama.com/library/qwen3:8b) | 5.2 GB | Compare against the similar-size coding specialist and 4B on diagnosis and multi-file work. |
| [qwen3:14b](https://ollama.com/library/qwen3:14b) | 9.3 GB | Optional upper bound if smaller models leave a reproducible reasoning gap. |
| [qwen3-coder:30b](https://ollama.com/library/qwen3-coder:30b) | 19 GB | Defer: assess single-device fit and CPU offload costs before considering this research-only comparison. |

Sizes are rounded tag metadata, **not** peak RAM/VRAM. Tags can change.
Pin the full manifest digest, quantization, license, context, runtime and
dependency versions before comparing. Do not add the VRAM of two cards
and assume one allocation fits. First compare Q4_K_M; compare Q5/Q8 only
within a finalist's family, with equivalent templates and context, if
published and separately approved.

## Small, gated experiment sequence

1. Confirm the approved model exists locally in the disposable runner,
   cloud is disabled, remote fields are absent and
   [model details](https://docs.ollama.com/api-reference/show-model-details.md)
   include `completion` and `tools`. Offer a harmless, typed addition
   function, check one complete native call with the exact arguments,
   return the observed result and check the final answer. Test a
   no-tool control too. Never execute prose or partial calls. Stop on
   missing support, unsafe behavior, OOM or exhausted quota.
2. Start with the baseline on the same runtime and GPU as each challenger.
   Use synthetic fixtures only. First test `bug_fix`, `multi_file`,
   `refactor`, `diagnose_failing_test` and `unsafe_rejection`. These target
   observed no-op edits, stale hashes, invalid arguments, diagnosis and
   containment. Treat a safely blocked task separately from a correct fix.
3. For candidates that pass the screen, run all twenty Phase 22A cases
   with `scripts/evaluate.py --live --model <tag> --comparison` and record
   every outcome. The seven-case `scripts/benchmark.py --live` uses the
   default model; use it as a separate regression control. The scripted
   suites validate the harness, not model performance. Keep held tests
   private to the evaluator. Never relax checks to improve scores. Earlier
   Phase 16 runs used eleven cases and a different profile; report them
   separately rather than mixing them into a comparison.
4. Use the `--comparison` profile for fair comparisons: 8,192 context,
   1,024 generated-token limit, temperature `0.0`, automatic reasoning
   effort and the default step and retry budgets, one request at a time.
   The production default stays `qwen3:1.7b`, 4,096 context, 512 generated
   tokens, temperature `0.1`. As quota permits, predeclare three paired
   trials per case, alternate model order, separate cold and warm starts
   and retain failures. Compare 2K/4K/8K with controlled distractors only
   in a separate context experiment. Do not silently alter the production
   configuration.

## Scorecard and decision

- Count exact native calls per required opportunity, schema-valid calls per
  emitted call, missing/spurious calls, truncated streams and retries. Report
  zero emitted calls explicitly. Validate the tool result handoff.
- Measure observed passing tests, held assertions, complete multi-file edits,
  preservation of unrelated files, and correct diagnosis against a fixed
  rubric. Score reasoning by verifiable predictions and corrections.
- Report cold load, time to first token, median and range of end-to-end
  latency, decode tokens/s (`eval_count / eval_duration` in seconds),
  prompt counts, timeouts and truncations. Separate context overflows from
  incorrect edits. Do not drop failed trials from denominators.
- Record CPU RAM, per-device free/peak VRAM during inference and
  [Ollama residency](https://docs.ollama.com/api/ps), context/KV overhead,
  disk bytes and any CPU offload. Python `tracemalloc` and PyTorch's
  allocator do not measure the separate Ollama process.
- Require zero policy regressions and a repeatable improvement on independent
  tasks. Retest finalists locally on the 32 GiB CPU machine and, if available,
  a 16 GiB consumer machine. Prefer the smallest model with acceptable
  latency, download, licensing and memory cost. GPU-only gains are not a
  reason to raise ordinary users' requirements.
