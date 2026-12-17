# Local Knowledge Assistant

Each clean installation must build its own local index. Cache sentence-transformers/all-MiniLM-L6-v2 at revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 first. Raw source bytes, including line endings, affect compatibility. Keep weights and indexes private.

From the repository root with the default synthetic policy, CPU dependencies installed and MiniLM cached, run

```powershell
uv run --offline python scripts/knowledge.py build
uv run --offline python scripts/knowledge.py inspect
uv run --offline python scripts/knowledge.py query "How is card inclusion rate calculated?" -k 4
uv run --offline python scripts/knowledge.py evaluate
uv run --offline streamlit run dashboard.py
```

Choose AI Analyst → Knowledge Assistant. Select or edit a question and press Ask. Open cited excerpts to verify the answer. Clear result before intentionally repeating the same request. Data Analysis handles calculations separately. No automatic tool routing or index builds occur.

## Corpus and index

The SOURCES mapping in knowledge.py allows the [V1 guide](knowledge.md), printing identity from active business scope, eligibility, formulas and contribution arithmetic from the adoption bootstrap, and selected synthetic forecasting and anomaly paragraphs. The guide consolidates these sources and [sample limitations](../architecture/portfolio_dataset_v1.md). Implemented formulas take priority over historical catalogs and proposed metrics. Fiction-2 selected Last Value. No private research conclusions apply here. Exclude operating instructions, internal identifiers, historical plans and execution outputs.

Build writes data/processed/knowledge.npz with JSON metadata and a normalized 16 × 384 NumPy matrix. Inspect prints the embedded manifest, selection rules, SHA-256 hashes, UTC build time, revision and complete excerpts. Format v1 checks the matrix checksum, dimensions, norms, sources and reconstructed rows without pickle. Rebuild with the same build command after edits. Use only locally built indexes.

Heading paths accompany blank-line separated Markdown blocks. Preserve tables and fenced code as units and keep line ranges, without overlap. IDs hash path, heading, offset and body. Review moved sections and update frozen line labels separately. CPU sentence-transformers/all-MiniLM-L6-v2 at revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 loads locally. The tokenizer includes special tokens and headings. Oversized blocks fail the build for editorial splitting. Use --limit to lower the 256-token ceiling.

Exact cosine search keeps up to four positive scores in stable document order on ties, skipping repeated text and passages beyond 2,600 UTF-8 bytes of references. This conservative budget leaves room for a 400-character UI question and instructions. Zero excludes nonpositive alignment. It cannot determine support. Both negative controls retrieved material. No score represents confidence.

## Generation and verification

One local LangChain qwen3.5:4b call uses the installed digest, disabled thinking, temperature zero, 4,096 context and 512 output tokens. Require idle Ollama and at least 2,048 MiB free RAM and 5,400 MiB free VRAM. Release the LLM after generation. The schema requires answer and citations. Empty fields abstain. Validate IDs against supplied references and suppress invalid outputs while retaining evidence. Limited phrase checks screen price, calculation and unsupported claims. These can miss paraphrases or reject valid questions. Citation membership cannot verify factual support.

Frozen configs/llm/knowledge.json labels one sufficient passage per answerable question by document stem and starting line. Recall counts top-four hits and MRR averages reciprocal selected ranks with zero for misses. Exclude null labels and report French separately. The live command uses the first six cases and exclusively creates data/processed/knowledge-live.jsonl, flushing each result. Preserve that file. Manual review compares required points with cited text. No automated judge.

On December 17, 2026, English recall was 10/10 and MRR 0.90. All four labeled documents appeared at their expected passages. English contexts including controls used 1,847–2,566 bytes. French ranked first once. Neither generalization nor multilingual quality is established.

The initial live run produced four answers with valid IDs. The retail limitation and implemented list were supported. Comparison defined both metrics correctly but added an incorrect deck-count comparison. Interpretation made the same error. Forecasting failed validation or generation. Pricing abstained before inference. After scoring, the schema restricted IDs and a narrow check blocked the observed denominator error. No scored failures were rerun. Treat generated prose as experimental.
