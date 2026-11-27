# Clarity — local research writing workbench

A local web app for editing research prose and inspecting overlap against supplied source texts. Maximum **3,000 words per submission**, enforced by the server on both rewrite and analysis requests. Python 3.10+ is required; no Python packages or API keys are needed.

## Run

```sh
python3 app.py
```

Open http://127.0.0.1:8000. Stop with Ctrl+C. The server binds only to your computer. This is a local prototype, not a hardened multi-user service; do not expose it publicly.

## Workflow

1. Paste a draft of up to 3,000 words. A word is a Unicode letter/number/underscore sequence with optional internal apostrophes or hyphens; punctuation does not count.
2. Choose conservative editing or the optional local model, and sentence or paragraph scope. Conservative mode applies the same small phrase substitutions in either scope; it does not restructure sentences or paragraphs. It protects bracketed references, common author/year citations, URLs, and double-quoted passages. Unchanged output is valid if no supported phrase is present.
3. For similarity, add up to ten source titles and paste their actual text. Analyze the draft. Highlighted runs show overlap; hover for source labels. References below the draft list each match.
4. Download a self-contained JSON or text report. Reports include original text and analysis; store them appropriately. Analysis runs against the draft, not automatically against a previous rewrite. Paste a rewrite into the draft to analyze it.

## Optional fuller rewriting with Ollama

Install Ollama separately, start its local service, and install a model you can run, for example `ollama pull llama3.2`. Select the local Ollama option. The app calls only `http://127.0.0.1:11434/api/generate` and defaults to model `llama3.2`. Override the model with `OLLAMA_MODEL=your-model python3 app.py`. There is no cloud fallback. Model availability and memory requirements depend on your computer.

Model requests include the requested sentence/paragraph scope. Returned output is rejected if it exceeds 3,000 words or changes the extracted citation/number sequence. These guards cannot prove meaning preservation, comprehensive citation preservation, or factual correctness. Compare edits to the original; check qualifiers, formulas, names, references, and evidence before publication. Model paraphrasing can introduce errors despite instructions. No detector-evasion guarantee is made.

## What reports mean

- **AI-writing likelihood:** indeterminate, with no numeric probability. No validated authorship detector is configured. Sentence-length and transition-phrase observations describe style only; human academic writing can share these traits. They are not evidence of AI authorship.
- **Similarity:** the percentage of draft words covered by exact runs of six or more words found in supplied sources. Matching ignores case and punctuation. Overlapping coverage counts once across sources. The report includes source labels, character offsets, and excerpts. A six-word minimum intentionally misses shorter overlaps and paraphrases. It is not a semantic similarity tool.
- **Source availability:** only pasted source text is searched. Titles are user-supplied labels, not verified citations. No automatic web retrieval, paywalled corpus, student-paper database, or publisher database is included. No supplied sources produces “No sources checked”, not a 0% claim. Quoted/cited material is included in overlap and needs human interpretation.
- **Not Turnitin:** no equivalence, plagiarism verdict, fabricated source matches, or fabricated detection probabilities. Coverage is a reproducible lexical measurement, not an originality score.

## Privacy and limitations

Drafts and sources remain in browser/server memory; the app does not save them to a database or log request bodies. Optional Ollama receives draft text locally and has its own settings. Downloads contain your writing. Refreshing clears the workspace. Source text is limited to 200,000 characters per source and requests to 2.5 MB. UI font styling optionally loads Google Fonts; system fallback fonts work offline. Do not use this development server as a public service. No authentication, persistence, PDF export, broad internet search, or calibrated AI detector is included.

## Tests

```sh
python3 -m unittest discover -s tests -v
node --check static/app.js
```

Tests cover the 3,000/3,001-word boundary, citation/quotation preservation in conservative mode, exact overlap, highlight offsets, union coverage, unmatched sources, and absence of fabricated AI scores. Optional Ollama requires a separately installed running model and is not exercised by the offline tests.

## Render deployment

`render.yaml` provides a free-plan Blueprint using Gunicorn and a `/health` check. Install `requirements.txt` for hosted operation; run `gunicorn wsgi:app --bind 0.0.0.0:8000 --timeout 180` locally to exercise the same HTTP adapter. Hosted drafts are sent to your Render service for processing, not kept solely on your device. Ollama on your laptop is not reachable from a Render instance; conservative editing works without it.

Connect this repository in Render, choose New Blueprint, and apply `render.yaml`. A Render account and repository connection are required. The default lightweight deployment leaves the optional classifier disabled; unavailable detection never creates a score.

## Experimental AI-authorship classifier

The hosted adapter supports `ENABLE_AI_DETECTOR=1`. Install `requirements-detector.txt` instead of `requirements.txt` and provision enough memory for PyTorch plus the classifier. The free-plan configuration does not enable it because the model is memory intensive. First use downloads model weights; drafts are processed on the host, not sent to Hugging Face. The model download requires internet access.

Model: https://huggingface.co/openai-community/roberta-base-openai-detector. It was trained on GPT-2 output and is not validated here for contemporary models or academic manuscripts. The display is an experimental AI-class score, **not** a probability of AI authorship. The app analyzes all tokens in 450-token chunks and reports their token-weighted score plus raw per-chunk scores in JSON. It does not assign an authorship verdict. Inputs below 50 whitespace-delimited words are withheld as insufficient; this is a product guard, not a validated reliability threshold. Model failures return no score. Never interpret the result as proof or use it as the sole basis for academic penalties.

### Verification on 2026-11-26

Twelve automated tests passed, plus JavaScript syntax checks. The Gunicorn version was exercised in the browser: conservative editing changed “In order to assess” to “To assess”, analysis returned no invented score when disabled, and a JSON report downloaded successfully. A real CPU classifier smoke run processed a 55-word synthetic research sample (61 model tokens) and returned an AI-class score of 0.101517. This verifies inference executes; it is not an accuracy evaluation. The sample was written during development, so its low AI-class score also illustrates why this legacy classifier cannot establish authorship. Ollama is not installed in the test environment; fuller model rewriting remains unverified.

### Humanize workflow

Click **Humanize writing** to apply conservative clarity edits, expand the original comparison, and inspect the exact character changes. **Use this version for analysis** replaces the draft with the edited version; Analyze then runs against that draft. If no supported phrase is found, the app explicitly reports unchanged output. This is rule-based editing, not a general language-model paraphraser. No rewriting API credentials are configured. Fuller rewriting still needs a reachable model service; selecting Ollama on Render does not connect to your laptop. No 0% or below-10% AI result is promised or fabricated.

## Hosted AI rewriting (Groq)

In Render → this service → Environment, add **GROQ_API_KEY** as a secret. Obtain it from https://console.groq.com/keys; do not commit or paste it into chat. Optionally set `GROQ_MODEL` (default `openai/gpt-oss-120b`). The app uses the provider's chat-completions endpoint documented at https://console.groq.com/docs/api-reference. Save/redeploy, then the status strip will show “connected” (this indicates a key is present; the first request verifies it works). Select Full AI rewriting, choose a style, and confirm sending your draft to Groq. Provider pricing, limits and data handling apply; review its policy before submitting confidential text. No real provider call can be tested until a valid key is configured.

Academic, natural professional, and concise styles support sentence/paragraph scope. Provider failures, incomplete responses, word-limit violations, citation/number/URL/quotation sequence changes, and paragraph-count changes reject the output. Guardrails are pattern based, not a proof of semantic fidelity. Unsupported citation formats and changes in claims can escape checks; author review is required.

Hosted rewriting has a default global per-process limit of 30 attempts/hour; override `REWRITE_REQUESTS_PER_HOUR`. This is a basic usage guard, not durable distributed billing protection. Configure provider spend limits before public use. Drafts are sent to Groq only for explicitly confirmed hosted requests. AI detection is a separate local classifier and does not become enabled by adding a rewriting key. No provider is asked to invent an AI score.

You can import `.txt` drafts (250 KB maximum), download JSON/text reports, and download a self-contained HTML report for browser Print → Save as PDF. Reports safely escape draft content; imported text still must meet the 3,000-word submission limit.

## Whole-paper Manuscript Studio

The Whole research paper tab accepts up to **40,000 words**, 1 million extracted characters, and a **5 MB** TXT/DOCX/PDF file. This expands the total limit only for whole-paper mode; short drafts and every model submission remain strictly capped at 3,000 words. Sections are grouped at paragraph boundaries toward 1,800 words. A single paragraph above 3,000 words is rejected; correct its boundaries in the preview. No text is silently dropped to meet the limit.

Workflow: upload → inspect/correct extracted text → confirm preview and hosted processing → Humanize whole paper → inspect each section → download the rewritten TXT and HTML review report. A standalone References, Bibliography, or Works cited heading causes that heading and everything after it to remain unchanged. Other bibliography formats must be checked manually. DOCX tables are rejected to avoid treating structured results as prose. PDF has a 100-page limit; encrypted PDFs, image-only pages, and large page streams are rejected. PDF extraction may reorder columns and omit layout/equations. DOCX extracts top-level body paragraphs only: footnotes, tracked changes, text boxes, equations, images, headers and layout are not preserved. The downloadable result is a plain-text manuscript, not a faithful recreation of the original file.

Section edits use real Groq requests and the same structural/citation guards as short drafts. The UI shows before/after AI-class model results only when the optional local classifier is enabled; otherwise it explicitly shows unavailable/disabled. “Editing signals” are readability observations, not AI findings. No feature claims which exact sentences were authored by AI, and there is no 0–10% target or detector bypass guarantee. Failed sections block the full-paper download, while an HTML progress report remains available. Retry processes unfinished sections only. Cancellation waits for the current provider request to return.

Jobs run in daemon threads in a **single Gunicorn worker**, with at most two active jobs and eight retained jobs. They use in-memory state with 1-hour expiry for inactive jobs; restarts/deploys lose them. Only the unguessable job ID is kept in browser session storage; anyone holding that ID can access the job. Do not share it. There is no user account, durable queue, distributed rate limit, persistent manuscript store, or enterprise access control. Download results promptly; free Render instances can restart or sleep. This is a functional prototype, not institutional infrastructure. For multi-user production, add authentication, a durable queue/store with retention controls, and provider billing limits before scaling.

API: `POST /api/papers/extract` (multipart file), `POST /api/papers` (text, style, consent, preview_confirmed), `GET /api/papers/<id>`, and `POST /api/papers/<id>/{cancel,retry,delete}`. The read response includes originals, per-section results/errors, detection availability and, only upon success, reassembled text.
