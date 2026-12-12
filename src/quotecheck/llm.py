"""Ask Claude for a verbatim quote per claim. Replies are cached so runs replay without a key."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from .check import Verdict, apply_verbatim_rule

CACHE_DIR = Path("results/cache")
HAIKU = "claude-haiku-5-5"
SONNET = "claude-sonnet-5-5"
MAX_QUOTES = 3

SYSTEM = """You check an AI-written summary against its source, one statement at a time, so \
that a person can sign it off.

A summary shortens, rewords and combines what the source says. That is fine. A statement is \
supported when a careful reader of the source would agree that the source says this, even in \
other words or spread over several sentences.

A statement is not supported when it adds something the source does not say (a fact, a name, a \
number, a date, a cause, a quote, an opinion or a conclusion), or when it conflicts with the \
source (wrong person, wrong number, wrong order, more certain than the source). Do not use your \
own knowledge of the world: a statement that is true but not in the source is not supported. \
Small differences in wording, tense or emphasis that leave the facts unchanged are not a reason \
to reject a statement.

For a supported statement, give one to three quotes from the source that back it. Copy each \
quote character for character: same words, same spelling, same punctuation. Do not paraphrase, \
do not fix typos, do not shorten with "...". Keep each quote short, a sentence or part of one.

For a statement that is not supported, give no quotes, and say in a few words which part is \
missing from the source or conflicts with it.

Reply with JSON only, one entry per statement, in this shape:
{"results": [{"id": 1, "quotes": ["exact passage from the source"]},
{"id": 2, "problem": "the source does not give a date", "quotes": []}]}"""


@dataclass
class Completion:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float | None
    seconds: float


class Backend(Protocol):
    def complete(self, system: str, user: str, model: str) -> Completion: ...


class ClaudeCLI:
    """Calls Claude through the Claude Code CLI in print mode: no tools, no user settings."""

    def complete(self, system: str, user: str, model: str) -> Completion:
        started = time.time()
        command = [
            "claude", "-p", "--model", model, "--output-format", "json", "--tools", "",
            "--system-prompt", system, "--strict-mcp-config", "--setting-sources", "",
        ]  # fmt: skip
        proc = subprocess.run(
            command,
            input=user,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
            cwd=tempfile.gettempdir(),
        )
        if proc.returncode != 0:
            raise RuntimeError(f"claude exited {proc.returncode}: {proc.stderr[:500]}")
        events = json.loads(proc.stdout)
        result = events[-1] if isinstance(events, list) else events
        if result.get("is_error"):
            raise RuntimeError(f"claude error: {str(result.get('result'))[:500]}")
        usage = result.get("usage", {})
        return Completion(
            text=result["result"],
            model=model,
            input_tokens=usage.get("input_tokens", 0)
            + usage.get("cache_creation_input_tokens", 0)
            + usage.get("cache_read_input_tokens", 0),
            output_tokens=usage.get("output_tokens", 0),
            cost_usd=result.get("total_cost_usd"),
            seconds=time.time() - started,
        )


class AnthropicAPI:
    """Calls the Messages API directly. Needs ANTHROPIC_API_KEY and the `api` extra."""

    def __init__(self) -> None:
        import anthropic

        self.client = anthropic.Anthropic()

    def complete(self, system: str, user: str, model: str) -> Completion:
        started = time.time()
        message = self.client.messages.create(
            model=model, max_tokens=4096, system=system,
            messages=[{"role": "user", "content": user}],
        )  # fmt: skip
        text = "".join(block.text for block in message.content if block.type == "text")
        return Completion(text, model, message.usage.input_tokens, message.usage.output_tokens,
                          None, time.time() - started)  # fmt: skip


class Replay:
    """Fails on a cache miss. Used when rebuilding results from the committed cache."""

    def complete(self, system: str, user: str, model: str) -> Completion:
        raise LookupError("not in cache, and no live backend was asked for (use --live)")


def default_backend() -> Backend:
    return AnthropicAPI() if os.environ.get("ANTHROPIC_API_KEY") else ClaudeCLI()


class Cached:
    def __init__(self, backend: Backend, directory: Path = CACHE_DIR) -> None:
        self.backend = backend
        self.directory = directory

    def path(self, system: str, user: str, model: str) -> Path:
        key = hashlib.sha256(json.dumps([model, system, user]).encode()).hexdigest()[:32]
        return self.directory / model / f"{key}.json"

    def complete(self, system: str, user: str, model: str) -> Completion:
        path = self.path(system, user, model)
        if path.exists():
            return Completion(**json.loads(path.read_text()))
        completion = self.backend.complete(system, user, model)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(completion), indent=1))
        return completion


def build_prompt(source: str, claims: Sequence[str]) -> str:
    listed = "\n".join(f"{i}. {' '.join(c.split())}" for i, c in enumerate(claims, 1))
    return f"SOURCE:\n<<<\n{source}\n>>>\n\nSTATEMENTS:\n{listed}"


def last_results(text: str) -> list:
    """The "results" list of the last JSON object in the reply that has one.

    A model sometimes writes an answer and then a corrected one. The last one is its answer.
    """
    decoder = json.JSONDecoder()
    found: list | None = None
    at = text.find("{")
    while at >= 0:
        try:
            value, end = decoder.raw_decode(text, at)
        except json.JSONDecodeError:
            end = at + 1
        else:
            if isinstance(value, dict) and isinstance(value.get("results"), list):
                found = value["results"]
        at = text.find("{", end)
    if found is None:
        raise ValueError(f"no JSON results in reply: {text[:200]!r}")
    return found


def parse_reply(text: str, n: int) -> dict[int, tuple[list, str]]:
    """Read the JSON reply into {claim number: (quotes, problem)}.

    Raises ValueError when the reply is not JSON.
    """
    results = last_results(text)
    out: dict[int, tuple[list, str]] = {}
    for entry in results:
        if not isinstance(entry, dict):
            continue
        number = entry.get("id")
        if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= n:
            continue
        quotes = entry.get("quotes")
        if isinstance(quotes, str):
            quotes = [quotes]
        if not isinstance(quotes, list):
            quotes = []
        problem = entry.get("problem")
        problem = " ".join(problem.split()) if isinstance(problem, str) else ""
        out.setdefault(number, ([q for q in quotes if q][:MAX_QUOTES], problem))
    return out


@dataclass
class Result:
    verdicts: list[Verdict]
    calls: list[Completion]


def check(source: str, claims: Sequence[str], backend: Backend, model: str) -> Result:
    """One call for all claims about one source. Anything the model gets wrong fails closed:
    a reply that cannot be read, a missing entry or a quote that is not in the source all end
    as "not supported", which sends the claim to a person."""
    if not claims:
        return Result([], [])
    completion = backend.complete(SYSTEM, build_prompt(source, claims), model)
    try:
        answers = parse_reply(completion.text, len(claims))
    except ValueError:  # includes json.JSONDecodeError
        note = "the model's reply could not be read"
        return Result([Verdict(c, False, note=note) for c in claims], [completion])
    verdicts = []
    for i, claim in enumerate(claims, 1):
        if i not in answers:
            verdicts.append(Verdict(claim, False, note="the model gave no answer for this claim"))
        else:
            verdicts.append(apply_verbatim_rule(source, claim, *answers[i]))
    return Result(verdicts, [completion])
