# quotecheck

An AI model writes a summary of a meeting, an interview or an inspection. Before anyone signs it off, somebody has to check every sentence against what was actually said. quotecheck does the first pass of that check. You give it the source text and the list of statements. For each statement it shows the exact quote from the source that supports it, or it sends the statement to a person.

One rule is fixed in code. A quote counts only if it is in the source word for word. If a model returns a quote that is not there, the statement is treated as not supported.

## Results

I tested on 1,092 sentences from 200 AI-written news summaries in [RAGTruth](https://github.com/ParticleMedia/RAGTruth). Human annotators marked the parts of each summary that the article does not support. That gives 71 unsupported sentences (6.5%), and the job is to catch them. I ran this on 12 December 2026.

| System | Precision | Recall | F1 | F1 95% CI | Balanced accuracy | BA 95% CI | Sent to review | Cost per 100 statements |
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

Precision is the share of flagged sentences that the annotators had marked too. Recall is the share of the 71 that were caught. "Sent to review" is how much of the summary a person still has to read.

The two Claude models catch 80% and 83% of the marked sentences and send about a fifth of all sentences to a person. The local method with the same recall (`nli`) sends 39%. The best model system beats the best local one by 0.21 F1 (0.13 to 0.28, paired over the same sources).

Haiku costs 2 cents per 100 statements and Sonnet 31 cents. The gap between them is 0.04 F1, with an interval from just below zero to 0.09, so I cannot say Sonnet is better on this data. Letting Sonnet re-check only the summaries where Haiku flagged something gave the best F1 and the shortest review list, at about 70% of Sonnet's cost. It is 0.07 F1 above Haiku alone (0.02 to 0.11) and 0.03 above Sonnet alone (0.01 to 0.05).

Precision is low everywhere: at best one flag in three matches a human mark. The next section shows that part of this is the labels.

## Where it goes wrong

The best system made 14 misses and 117 false flags. I read all 14 misses and 14 false flags picked at random. The cases are in [`docs/error-review.md`](docs/error-review.md).

Of the 14 false flags, 8 were statements that do add or change a detail. One summary says a man was shot eight times where the article says eight shots were fired and five hit. The annotators had not marked these. In 4 the model was too strict, and 2 I could not call.

Of the 14 misses, 4 were real: an invented detail inside a sentence that is otherwise supported, where the model quoted for the supported part. 7 were small wording differences that the annotators marked ("600,000" for "over 600,000"). In 3 the source does say what the sentence says, as far as I can tell.

So the labels are stricter than the model on wording and looser on added detail. This is one reading of 28 cases, not a second set of labels.

## How it works

```mermaid
flowchart LR
    A[Source text] --> C[Model: quote the source<br>for each statement, or give none]
    B[Statements] --> C
    C --> D{Is every quote in the<br>source word for word?}
    D -- yes --> E[Supported<br>quote and character offsets]
    D -- no quote, or not found --> F[Needs a person<br>with the model's reason]
```

The model gets the source and the numbered statements in one call. It returns up to three quotes per statement, or no quote and a short reason. The code then searches the source for each quote. Only whitespace may differ. A reply that cannot be read, a missing answer and a quote that is not in the source all end the same way: the statement goes to a person.

The local methods (`lexical`, `embedding`, `nli`) pick the passage of the source that fits the statement best and compare its score with a threshold. Their quote is always a real passage, but it may have little to do with the statement.

## Run it

```bash
git clone https://github.com/vali-mohammadi/quotecheck && cd quotecheck
uv sync
uv run quotecheck demo          # a made-up inspection note and six statements, no key needed
uv run pytest
```

To check your own text, one statement per line in the claims file:

```bash
uv run quotecheck check --source notes.txt --claims claims.txt --method haiku
uv run quotecheck check --source notes.txt --claims claims.txt --method lexical   # no model
```

The model methods use `ANTHROPIC_API_KEY` if it is set, and the Claude Code CLI if not. The exit code is 1 when any statement needs review.

To rebuild the table:

```bash
uv sync --extra local           # sentence-transformers, for the embedding and NLI methods
uv run quotecheck fetch         # 37 MB from the RAGTruth repository
uv run quotecheck eval          # replays the stored model replies in results/cache
```

## How I set it up

RAGTruth has six summaries per article. I split by article, by the hash of its id: 100 articles for the test set, 150 for development, two summaries each. I cut the summaries into sentences. A sentence is unsupported when a marked span touches it.

I tuned passage size and threshold for the three local methods on the development set, and wrote the prompt there in three rounds. Then I ran the test set once. Intervals are 95% bootstrap intervals over articles. More detail is in [`docs/method.md`](docs/method.md), and every sentence with every system's answer is in [`results/test/per_item.csv`](results/test/per_item.csv).

## What did not help

The verbatim rule did not improve the score. It rejected 13 of Haiku's quotes and 2 of Sonnet's, all on sentences the annotators had accepted. Most differed from the source by a curly apostrophe or a capital letter. I keep the rule strict anyway. It is the reason a reviewer can trust that a displayed quote is in the source.

Flagging sentences that contain a number the source never writes added 2 flags to Haiku's 214, both wrong.

Embedding similarity was worse than plain word overlap (0.16 against 0.26 F1).

## Limits

The labels come from one dataset of news summaries, written by 2023 models. The sentence labels are derived from marked spans, and my error review suggests the spans miss some added details. Precision against them understates how often a flag is useful. I did not measure by how much.

71 unsupported sentences is a small number. The intervals are wide, and differences of a few points between systems mean little.

A sentence is the unit. A sentence with one wrong detail is flagged as a whole, and a quote can back the true part of a sentence while the wrong part slips through. That was the main kind of real miss.

2 of 200 Sonnet replies were not valid JSON. Their 13 sentences went to review, which is the intended behaviour but costs review time.

It is English only, the sources are short (about 570 words on average), and I did not test transcripts of speech. Costs are what the Claude Code CLI reported.

## Credits

Data: Niu et al., [RAGTruth](https://github.com/ParticleMedia/RAGTruth) (2024), MIT licence. Local models: [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [nli-deberta-v3-small](https://huggingface.co/cross-encoder/nli-deberta-v3-small), both Apache 2.0. Scoring a claim by its best-matching source sentence with an NLI model follows SummaC (Laban et al., 2022).

MIT licence.
