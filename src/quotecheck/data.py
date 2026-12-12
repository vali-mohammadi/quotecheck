"""RAGTruth summaries as sentence-level claims with human labels, and a hash-based split."""

from __future__ import annotations

import hashlib
import json
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .text import split_sentences, tokens

RAW_DIR = Path("data/raw")
BASE_URL = "https://raw.githubusercontent.com/ParticleMedia/RAGTruth/main/dataset/"
FILES = ("response.jsonl", "source_info.jsonl")

TEST_SOURCES = 100
DEV_SOURCES = 150
RESPONSES_PER_SOURCE = 2
MIN_WORDS = 4


@dataclass(frozen=True)
class Claim:
    text: str
    unsupported: bool  # a human marked part of this sentence as not backed by the source
    kinds: tuple[str, ...]  # RAGTruth label types of the marked parts


@dataclass(frozen=True)
class Doc:
    """One AI-written summary of one source, cut into sentences."""

    response_id: str
    source_id: str
    writer: str  # the model that wrote the summary
    source: str
    claims: tuple[Claim, ...]


def fetch(directory: Path = RAW_DIR) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        target = directory / name
        if not target.exists():
            print(f"downloading {name}")
            urllib.request.urlretrieve(BASE_URL + name, target)  # noqa: S310


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def to_claims(response: str, labels: list[dict]) -> tuple[Claim, ...]:
    """Cut a response into sentences. A sentence is unsupported when a labelled span touches it.

    Sentences under MIN_WORDS content words and lead-ins that end in a colon ("Here is a
    summary:") are dropped: they state nothing that a source could support.
    """
    claims = []
    for sentence in split_sentences(response):
        if sentence.text.endswith(":") or len(tokens(sentence.text)) < MIN_WORDS:
            continue
        kinds = tuple(
            sorted(
                {
                    label["label_type"]
                    for label in labels
                    if label["start"] < sentence.end and label["end"] > sentence.start
                }
            )
        )
        claims.append(Claim(sentence.text, bool(kinds), kinds))
    return tuple(claims)


def load(directory: Path = RAW_DIR) -> list[Doc]:
    """All summaries of news articles that the annotators did not mark as broken."""
    sources = {}
    with (directory / "source_info.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            if row["task_type"] == "Summary":
                sources[row["source_id"]] = row["source_info"]
    docs = []
    with (directory / "response.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            if row["source_id"] not in sources or row["quality"] != "good":
                continue
            claims = to_claims(row["response"], row["labels"])
            if claims:
                docs.append(
                    Doc(
                        row["id"], row["source_id"], row["model"], sources[row["source_id"]], claims
                    )
                )
    return docs


def split(docs: list[Doc]) -> dict[str, list[Doc]]:
    """Split by source, so the six summaries of one article never straddle dev and test.

    Sources are ordered by the hash of their id: the first TEST_SOURCES are the test set, the
    next DEV_SOURCES the dev set. Of each source's summaries, the RESPONSES_PER_SOURCE with the
    lowest id hash are kept. Nothing depends on file order.
    """
    by_source: dict[str, list[Doc]] = {}
    for doc in docs:
        by_source.setdefault(doc.source_id, []).append(doc)
    ordered = sorted(by_source, key=digest)
    parts = {
        "test": ordered[:TEST_SOURCES],
        "dev": ordered[TEST_SOURCES : TEST_SOURCES + DEV_SOURCES],
    }
    out = {}
    for name, ids in parts.items():
        out[name] = [
            doc
            for source_id in ids
            for doc in sorted(by_source[source_id], key=lambda d: digest(d.response_id))[
                :RESPONSES_PER_SOURCE
            ]
        ]
    return out
