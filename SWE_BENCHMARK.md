# SWE-bench A/B Benchmark Guide

`scripts/swebench_ab.py` runs an end-to-end A/B evaluation on **SWE-bench Lite / Verified** (or any local `.jsonl` task list), comparing the exact same coding-agent tool loop under two conditions:

| Condition | Tools Exposed | Prompt & Memory |
| :--- | :--- | :--- |
| **A (`baseline`)** | `run_command`, `read_file`, `edit_file`, `search_text`, `submit_patch` | Standard coding-agent prompt |
| **B (`sp_plus`)** | Same tools **+ `sp_fact`** (`sp.py fact set/get/list`) | SP++ Lean Mode, Ponytail Minimal Diffs, and `sp.py recall` / `sp.py save` session state |

The runner automatically handles isolated `git checkout <base_commit>` per instance, `git diff` patch capture, token/cost tracking, and exponential-backoff retries on HTTP `429/500/502/503/504`.

---

## 1. Quick Dry Run (Zero API Spend)

Validate dataset loading, A/B reporting, and JSONL output locally:

```bash
python scripts/swebench_ab.py \
  --preset gemini \
  --dataset-file tests/sample_swebench.jsonl \
  --limit 2 \
  --dry-run \
  --out-dir results_dry
```

---

## 2. Running Live with Gemini (`--preset gemini`)

`--preset gemini` automatically configures `https://generativelanguage.googleapis.com/v1beta/openai/` and reads `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) from the environment:

```bash
pip install -q datasets
export GEMINI_API_KEY="your-gemini-api-key"

python scripts/swebench_ab.py \
  --preset gemini \
  --model gemini-flash-lite-latest \
  --dataset princeton-nlp/SWE-bench_Lite \
  --offset 0 \
  --limit 10 \
  --max-turns 12 \
  --out-dir results_gemini
```

### Other OpenAI-Compatible Providers (OpenAI, OpenRouter, Groq, Ollama)

```bash
export OPENAI_API_KEY="your-key"
python scripts/swebench_ab.py \
  --dataset princeton-nlp/SWE-bench_Lite \
  --limit 20 \
  --model gpt-4o-mini \
  --max-turns 12 \
  --out-dir results_swebench
```

### Running on Google Colab

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/deprofessorie/session-pilot-pro-plus/blob/master/notebooks/swebench_colab.ipynb)

Use the ready-to-run notebook [`notebooks/swebench_colab.ipynb`](notebooks/swebench_colab.ipynb), or run manually:
1. Add `GEMINI_API_KEY` in Colab **Secrets** (left sidebar) and enable **Notebook access**.
2. Clone this repo (`git clone https://github.com/deprofessorie/session-pilot-pro-plus.git /content/sp_plus`) and run:
   ```python
   from google.colab import userdata
   import os
   os.environ["GEMINI_API_KEY"] = userdata.get("GEMINI_API_KEY")
   ```
3. Execute `python3 /content/sp_plus/scripts/swebench_ab.py --preset gemini --model gemini-flash-lite-latest --limit 5 --max-turns 12 --out-dir /content/results_gemini`.

---

## 3. Output Artifacts

Each run writes:
- `predictions_baseline.jsonl` — Official `swebench` prediction format for Condition A
- `predictions_sp_plus.jsonl` — Official `swebench` prediction format for Condition B
- `ab_metrics.json` — Per-instance token, turn, latency, and status breakdown
- `ab_report.md` — Side-by-side summary table

---

## 4. Scoring Resolve Rate (Docker / Modal)

Because Kaggle and Colab containers do not run a local Docker daemon, score `predictions_*.jsonl` on a machine with Docker or via **Modal** (`pip install swebench modal`):

```bash
# Score Baseline
python -m swebench.harness.run_evaluation \
  --dataset_name princeton-nlp/SWE-bench_Lite \
  --predictions_path results_gemini/predictions_baseline.jsonl \
  --max_workers 2 \
  --run_id baseline \
  --modal true

# Score Session Pilot Pro Plus
python -m swebench.harness.run_evaluation \
  --dataset_name princeton-nlp/SWE-bench_Lite \
  --predictions_path results_gemini/predictions_sp_plus.jsonl \
  --max_workers 2 \
  --run_id sp_plus \
  --modal true
```

*(Omit `--modal true` when running with local Docker Desktop/Engine.)*
