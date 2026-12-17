<h1 align="center">quotecheck</h1>

<p align="center">
  <b>Checks the statements in an AI-written summary against the source text.<br>
  Each one gets the exact quote that backs it, or goes to a person.</b><br>
  <sub>On 1,092 sentences with 71 human-marked errors, Haiku caught 80% and sent 20% of all sentences to review, for 2 cents per 100 statements.</sub>
</p>

<p align="center">
  <a href="https://github.com/vali-mohammadi/quotecheck/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/vali-mohammadi/quotecheck/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="Claude Haiku and Sonnet" src="https://img.shields.io/badge/models-Claude%20Haiku%20%7C%20Sonnet-D97757">
  <img alt="Evaluated on RAGTruth" src="https://img.shields.io/badge/eval-RAGTruth-555555">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>

https://github.com/user-attachments/assets/d3856339-52e5-40e6-9601-c347bcfeb65e

## Try it with your coding agent

Clone the repo, open it in Claude Code or any coding agent, and paste:

```text
Walk me through this repo in 10 minutes. Show real output, not summaries.
1. Read README.md and src/quotecheck/check.py. In 5 sentences: what counts as "supported".
2. Run `uv sync` and `uv run quotecheck demo` (no API key). Show statement 6 and say why a
   word-overlap check would have passed it.
3. Run `uv run quotecheck check --source src/quotecheck/demo_data/inspection_note.txt --claims src/quotecheck/demo_data/claims.txt --method lexical`, then `uv run pytest`.
4. Open results/test/table.md and docs/error-review.md. Which number would you not trust, and why?
Don't commit, push, or touch files outside this folder.
```

<details>
<summary>A prompt for product managers</summary>

```text
Explain this repository to me like a product manager, no code, under 300 words: what it checks
in an AI-written summary, what a person still has to do, what the test on 1,092 sentences shows
and what it does not, and what you would worry about before using it on meeting notes or
inspection reports. End with three questions to ask a team that wants to use something like this.
```
</details>

## Results

Tested on 1,092 sentences from 200 AI-written news summaries in [RAGTruth](https://github.com/ParticleMedia/RAGTruth). Human annotators marked the parts of each summary that the article does not support, which gives 71 unsupported sentences (6.5%). The job is to catch them. Run on 12 December 2026.

| System | Precision | Recall | F1 | Sent to review | Cost per 100 statements |
|---|:-:|:-:|:-:|:-:|:-:|
| flag everything | 0.07 | 1.00 | 0.12 | 100% | 0 |
| lexical (word overlap) | 0.17 | 0.52 | 0.26 | 20% | 0 |
| nli (local model) | 0.13 | 0.80 | 0.23 | 39% | 0 |
| haiku | 0.27 | 0.80 | 0.40 | 20% | $0.02 |
| sonnet | 0.30 | 0.83 | 0.44 | 18% | $0.31 |
| haiku, then sonnet | 0.33 | 0.80 | 0.47 | 16% | $0.22 |

- **Haiku and Sonnet catch 80% and 83% of the marked sentences** and send about a fifth of all sentences to a person. The local method with the same recall (`nli`) sends 39%. The best model system beats the best local one by 0.21 F1 (0.13 to 0.28, paired over the same sources).
- **Sonnet is not clearly better than Haiku here.** The gap is 0.04 F1, with an interval from just below zero to 0.09, at $0.31 against $0.02 per 100 statements.
- **Haiku first, Sonnet only where Haiku flagged something, gave the best F1 and the shortest review list**, at about 70% of Sonnet's cost. It is 0.07 F1 above Haiku alone (0.02 to 0.11) and 0.03 above Sonnet alone (0.01 to 0.05).

<sub>Precision is the share of flagged sentences that the annotators had marked too. Recall is the share of the 71 that were caught. "Sent to review" is how much of the summary a person still has to read. Precision is low everywhere: at best one flag in three matches a human mark, and part of that is the labels (see below). Costs are what the Claude Code CLI reported.</sub>

<details>
<summary>Full table, with intervals and balanced accuracy</summary>

95% bootstrap intervals over articles. Source: [`results/test/table.md`](results/test/table.md). Every sentence with every system's answer is in [`results/test/per_item.csv`](results/test/per_item.csv).

| System | Precision | Recall | F1 | F1 95% CI | Balanced accuracy | BA 95% CI | Sent to review | Cost per 100 |
|---|---|---|---|---|---|---|---|---|
| flag nothing | 0.00 | 0.00 | 0.00 | 0.00 to 0.00 | 0.50 | 0.50 to 0.50 | 0% | 0 |
| random | 0.07 | 0.07 | 0.07 |  | 0.50 |  | 6% | 0 |
| flag everything | 0.07 | 1.00 | 0.12 | 0.10 to 0.15 | 0.50 | 0.50 to 0.50 | 100% | 0 |
| lexical | 0.17 | 0.52 | 0.26 | 0.20 to 0.33 | 0.67 | 0.61 to 0.73 | 20% | 0 |
| embedding | 0.11 | 0.28 | 0.16 | 0.10 to 0.22 | 0.56 | 0.51 to 0.62 | 16% | 0 |
| nli | 0.13 | 0.80 | 0.23 | 0.18 to 0.28 | 0.72 | 0.67 to 0.77 | 39% | 0 |
| haiku | 0.27 | 0.80 | 0.40 | 0.33 to 0.47 | 0.82 | 0.77 to 0.87 | 20% | $0.02 |
| sonnet | 0.30 | 0.83 | 0.44 | 0.37 to 0.50 | 0.85 | 0.80 to 0.89 | 18% | $0.31 |
| haiku + number rule | 0.26 | 0.80 | 0.40 | 0.33 to 0.46 | 0.82 | 0.77 to 0.87 | 20% | $0.02 |
| haiku, then sonnet | 0.33 | 0.80 | 0.47 | 0.39 to 0.54 | 0.84 | 0.79 to 0.89 | 16% | $0.22 |
</details>

<details>
<summary>How it was evaluated</summary>

The test set is 100 articles split off by hash, two summaries each. Thresholds and the prompt were tuned on 150 other articles, and the test set was run once. Method notes are in [`docs/method.md`](docs/method.md).
</details>

## What happened

From `uv run quotecheck demo`: a made-up inspection note and six statements from an AI-written summary of it. The method is a stored Sonnet reply, then the verbatim rule.

| Step | |
|---|---|
| **1. Backed by a quote** | Statement 2, "All four fire extinguishers in the loading bay were inside their service date", is supported by `source[156:237]`, shown word for word. Statements 1 and 4 are supported the same way. |
| **2. Invented detail** | Statements 3 and 5 add an automatic closer on the fire door and an order confirmation that the note says it did not see. No quote exists, so both go to a person. |
| **3. One wrong number** | Statement 6 says "twelve of the fourteen" people had up-to-date training. The note says eleven. It goes to a person. |
| **4. The baseline** | Result: 3 of 6 supported, 3 sent to review. A word-overlap check would have passed statements 3, 5 and 6. The demo prints this comparison. |

## How it works

```mermaid
flowchart LR
    A[Source text] --> C[Model: quote the source<br>for each statement, or give none]
    B[Statements] --> C
    C --> D{Is every quote in the<br>source word for word?}
    D -- yes --> E[Supported<br>quote and character offsets]
    D -- no quote, or not found --> F[Needs a person<br>with the model's reason]
```

- **One call per summary.** The model gets the source and the numbered statements. It returns up to three quotes per statement, or no quote and a short reason.
- **The verbatim rule is fixed in code.** The code searches the source for each quote, and only whitespace may differ. A reply that cannot be read, a missing answer and a quote that is not in the source all end the same way: the statement goes to a person.
- **Local methods** (`lexical`, `embedding`, `nli`) pick the passage that fits the statement best and compare its score with a threshold. Their quote is always a real passage, but it may have little to do with the statement.

The rule is in [`src/quotecheck/check.py`](src/quotecheck/check.py) (`apply_verbatim_rule`). The exit code of `check` is 1 when any statement needs review.

## Run it

Needs Python 3.11 or newer and [uv](https://docs.astral.sh/uv/). The demo needs no key:

```bash
git clone https://github.com/vali-mohammadi/quotecheck && cd quotecheck
uv sync
uv run quotecheck demo
uv run pytest
```

Check your own text, one statement per line in the claims file:

```bash
uv run quotecheck check --source notes.txt --claims claims.txt --method haiku
uv run quotecheck check --source notes.txt --claims claims.txt --method lexical   # no model
```

The model methods use `ANTHROPIC_API_KEY` if it is set, and the Claude Code CLI if not.

<details>
<summary>Rebuild the results table</summary>

```bash
uv sync --extra local           # sentence-transformers, for the embedding and NLI methods
uv run quotecheck fetch         # 37 MB from the RAGTruth repository
uv run quotecheck eval          # replays the stored model replies in results/cache
```
</details>

<details>
<summary>Where the errors are</summary>

The best system made 14 misses and 117 false flags. All 14 misses and 14 false flags picked at random were read one by one. The cases are in [`docs/error-review.md`](docs/error-review.md).

- **False flags.** Of 14, 8 were statements that do add or change a detail, which the annotators had not marked (one summary says a man was shot eight times where the article says eight shots were fired and five hit). In 4 the model was too strict, and 2 were unclear.
- **Misses.** Of 14, 4 were real: an invented detail inside a sentence that is otherwise supported, where the model quoted for the supported part. 7 were small wording differences that the annotators marked ("600,000" for "over 600,000"). In 3 the source does seem to say what the sentence says.

So the labels are stricter than the model on wording and looser on added detail. This is one reading of 28 cases, not a second set of labels.
</details>

<details>
<summary>What did not help</summary>

- **The verbatim rule did not improve the score.** It rejected 13 of Haiku's quotes and 2 of Sonnet's, all on sentences the annotators had accepted. Most differed from the source by a curly apostrophe or a capital letter. It stays strict anyway: it is the reason a reviewer can trust that a displayed quote is in the source.
- **A number rule.** Flagging sentences that contain a number the source never writes added 2 flags to Haiku's 214, both wrong.
- **Embedding similarity** was worse than plain word overlap (0.16 against 0.26 F1).
</details>

## Known gaps

- **One dataset.** The labels come from news summaries written by 2023 models. The sentence labels are derived from marked spans, and the error review suggests the spans miss some added details. Precision against them understates how often a flag is useful. I did not measure by how much.
- **71 unsupported sentences is a small number.** The intervals are wide, and differences of a few points between systems mean little.
- **A sentence is the unit.** A sentence with one wrong detail is flagged as a whole, and a quote can back the true part of a sentence while the wrong part slips through. That was the main kind of real miss.
- **Unreadable replies cost review time.** 2 of 200 Sonnet replies were not valid JSON. Their 13 sentences went to review, which is the intended behaviour.
- English only. The sources are short (about 570 words on average) and I did not test transcripts of speech.

Checking summaries of your own notes? [Open an issue](https://github.com/vali-mohammadi/quotecheck/issues/new/choose).

## Follow Agent Deployed

Agent Deployed simulates one piece of a real company, then solves its problem with AI agents.

<p>
  <a href="https://www.youtube.com/@AgentDeployed"><img alt="YouTube" src="https://img.shields.io/badge/YouTube-Agent%20Deployed-FF0000?logo=youtube&logoColor=white"></a>
  <a href="https://www.instagram.com/agentdeployed/"><img alt="Instagram" src="https://img.shields.io/badge/Instagram-Agent%20Deployed-E4405F?logo=instagram&logoColor=white"></a>
  <a href="https://www.linkedin.com/in/vali-mohammadi/"><img alt="LinkedIn" src="https://img.shields.io/badge/LinkedIn-Vali%20Mohammadi-0A66C2?logo=data:image/svg%2bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0yMC40NDcgMjAuNDUyaC0zLjU1NHYtNS41NjljMC0xLjMyOC0uMDI3LTMuMDM3LTEuODUyLTMuMDM3LTEuODUzIDAtMi4xMzYgMS40NDUtMi4xMzYgMi45Mzl2NS42NjdIOS4zNTFWOWgzLjQxNHYxLjU2MWguMDQ2Yy40NzctLjkgMS42MzctMS44NSAzLjM3LTEuODUgMy42MDEgMCA0LjI2NyAyLjM3IDQuMjY3IDUuNDU1djYuMjg2ek01LjMzNyA3LjQzM2MtMS4xNDQgMC0yLjA2My0uOTI2LTIuMDYzLTIuMDY1IDAtMS4xMzguOTItMi4wNjMgMi4wNjMtMi4wNjMgMS4xNCAwIDIuMDY0LjkyNSAyLjA2NCAyLjA2MyAwIDEuMTM5LS45MjUgMi4wNjUtMi4wNjQgMi4wNjV6bTEuNzgyIDEzLjAxOUgzLjU1NVY5aDMuNTY0djExLjQ1MnpNMjIuMjI1IDBIMS43NzFDLjc5MiAwIDAgLjc3NCAwIDEuNzI5djIwLjU0MkMwIDIzLjIyNy43OTIgMjQgMS43NzEgMjRoMjAuNDUxQzIzLjIgMjQgMjQgMjMuMjI3IDI0IDIyLjI3MVYxLjcyOUMyNCAuNzc0IDIzLjIgMCAyMi4yMjIgMGguMDAzeiIvPjwvc3ZnPg%3D%3D"></a>
</p>


## Licence

MIT. See [LICENSE](LICENSE). To cite this work, use [CITATION.cff](CITATION.cff).

Data: Niu et al., [RAGTruth](https://github.com/ParticleMedia/RAGTruth) (2024), MIT licence. Local models: [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [nli-deberta-v3-small](https://huggingface.co/cross-encoder/nli-deberta-v3-small), both Apache 2.0. Scoring a claim by its best-matching source sentence with an NLI model follows SummaC (Laban et al., 2022).
