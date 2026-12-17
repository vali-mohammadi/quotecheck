# Security

## Keys and private text

quotecheck sends the source text and the statements to Claude when you use the `haiku` or `sonnet` method. Do not use those methods on text you may not share. The `lexical`, `embedding` and `nli` methods run on your machine. Never commit an `ANTHROPIC_API_KEY` or paste one into an issue.

## Reporting a problem

Report security problems privately through a [GitHub security advisory](https://github.com/vali-mohammadi/quotecheck/security/advisories/new). If that is not available to you, open an issue that says you have a security report, without the details, and you will be contacted.

## Scope

This is a research tool, not a hardened service. It checks wording against a source, not whether the source is true, and it is tested on one dataset of news summaries. See "Known gaps" in the README.
