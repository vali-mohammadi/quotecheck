# Method notes

Detail that did not fit in the README.

## Data

RAGTruth has 5,658 AI-written summaries of 943 news articles, written by six models (GPT-4,
GPT-3.5, Mistral 7B and three Llama 2 sizes). Annotators marked every span of a summary that
the article does not support, with a type: evident or subtle, conflict or baseless information.
I use only the summary task. The question-answering and data-to-text tasks are not used.

Sentence labels are derived from the spans. I split each summary into sentences with a small
rule-based splitter (`text.split_sentences`). A sentence counts as unsupported when a marked
span overlaps it. Two kinds of sentence are dropped before anything is scored: lead-ins that
end in a colon ("Here is a summary of the article:") and fragments with fewer than four content
words. This was fixed before any method was run.

## Split

Sources are ordered by the SHA-256 hash of their id. The first 100 are the test set and the
next 150 the development set. For each source I keep the two summaries with the lowest hash of
their response id. All summaries of one article are in the same split.

| Split | Sources | Summaries | Sentences | Unsupported |
|---|---|---|---|---|
| dev | 150 | 300 | 1,651 | 104 (6.3%) |
| test | 100 | 200 | 1,092 | 71 (6.5%) |

I first planned three summaries per source. A trial on 10 development sources showed that
Sonnet costs about 1.5 cents per summary, so I cut it to two per source to stay inside the
budget. No test summary had been scored at that point.

## Methods

All methods give one answer per sentence: supported with a quote, or not supported.

- `lexical`: for each passage of the source (a run of consecutive sentences), the share of the
  claim's content words that the passage contains, weighted by how rare each word is in the
  source. The best passage is the quote. Below the threshold, the claim is flagged.
- `embedding`: cosine similarity between the claim and each passage, with `all-MiniLM-L6-v2`.
- `nli`: `cross-encoder/nli-deberta-v3-small` gives the probability that a passage entails the
  claim. To keep it fast, only the 5 passages closest to the claim by embedding are scored.
- `haiku`, `sonnet`: one call per summary with the source and the numbered sentences. The model
  returns up to three quotes per sentence, or none with a short reason. The code then looks for
  every quote in the source. If one is missing, the sentence is not supported.
- `haiku + number rule`: after Haiku, a sentence is also flagged when it has a number in digits
  that the source never writes.
- `haiku, then sonnet`: Sonnet checks a summary again only when Haiku flagged a sentence in it.
  Sonnet's answer then replaces Haiku's for that summary. On the test set this meant 200 Haiku
  calls and 118 Sonnet calls.

Tuned on dev (`results/tuned.json`): passage size (1 to 3 sentences) and threshold for the
three local methods, by F1. All three picked two-sentence passages.

The prompt (`llm.SYSTEM`) went through three rounds on 15 to 40 development sources with
Haiku, and one check on 10 sources with Sonnet. The first version asked that everything in the
statement match the source, and it flagged a third of all sentences. The final one says that a
summary may reword and combine, and asks for a reason when there is no quote. The parser was
also changed on dev, after Sonnet once wrote an answer followed by a corrected one: the last
JSON object in a reply now wins.

## Metrics

The positive class is "unsupported". Precision is the share of flagged sentences that the
annotators also marked. Recall is the share of marked sentences that were flagged. Balanced
accuracy is the mean of recall and the share of unmarked sentences that were passed. "Sent to
review" is the share of all sentences flagged.

Intervals are 95% bootstrap intervals with 2,000 resamples. Whole sources are resampled, not
sentences, because sentences about the same article are not independent. Paired differences
resample the same sources for both systems. `random` flags at the dev rate of 6.3% and is the
mean of 20 seeds.

Cost is what the Claude Code CLI reported for each call. It includes the CLI's own overhead in
input tokens, so direct API calls should cost somewhat less. I did not measure that.

## Model replies on the test set

| | Haiku | Sonnet |
|---|---|---|
| Calls | 200 | 200 |
| Replies that were not valid JSON | 0 | 2 (a trailing comma) |
| Sentences flagged because a quote was not in the source | 13 | 2 |
| Sentences flagged because the reply could not be read | 0 | 13 |

The 15 rejected quotes differed from the source in small ways: a straight apostrophe where the
source has a curly one (6), a capital letter (4), or a punctuation mark or a word changed (5).
All 15 sentences were ones the annotators had not marked.

## Recall by label type (caught / total)

| Type | lexical | nli | haiku | sonnet | haiku, then sonnet |
|---|---|---|---|---|---|
| Evident baseless info | 24 / 36 | 33 / 36 | 32 / 36 | 33 / 36 | 33 / 36 |
| Evident conflict | 10 / 24 | 16 / 24 | 21 / 24 | 20 / 24 | 20 / 24 |
| Subtle baseless info | 3 / 8 | 7 / 8 | 4 / 8 | 5 / 8 | 4 / 8 |
| Subtle conflict | 2 / 5 | 3 / 5 | 2 / 5 | 3 / 5 | 2 / 5 |

A sentence can carry more than one type, so the rows add up to 73, not 71.

## Spend

Model calls for the whole project cost 4.41 US dollars as reported by the CLI: 3.67 for the
test run (0.24 Haiku, 3.44 Sonnet), 0.72 for prompt work on dev, 0.02 for the demo replies.
Only the test and demo replies are kept in the repository.
