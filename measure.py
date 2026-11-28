#!/usr/bin/env python3
"""Measure what the tool changes: the same ten questions, without the style and with it.

It asks a real Claude Code agent, so it needs Claude Code and uses your Claude sign-in.
Nothing on your own style is touched: the test uses its own throwaway folders.

    python3 measure.py                 (ten questions, twice: about 3 minutes)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = os.environ.get("PLAIN_ANSWERS_MODEL", "sonnet")
QUESTIONS = [
    "How does git rebase differ from git merge?",
    "What is an API?",
    "What is a cookie on a website?",
    "What is the difference between RAM and storage?",
    "How does a password manager keep my passwords safe?",
    "What is a database index and when do I need one?",
    "What does it mean to deploy an app?",
    "What is two-factor authentication and should I turn it on?",
    "What is the cloud?",
    "How do I choose between a laptop with 8 GB and 16 GB of memory?",
]


def syllables(word: str) -> int:
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 0
    count = len(re.findall(r"[aeiouy]+", word))
    if word.endswith("e") and not word.endswith(("le", "ee")) and count > 1:
        count -= 1
    return max(1, count)


def score(answer: str) -> dict:
    """Plain numbers for how easy a text is to read. Code blocks and markup are left out."""
    text = re.sub(r"```.*?```", " ", answer, flags=re.S)
    text = re.sub(r"`[^`]*`|[*_#>|]", " ", text)
    words = re.findall(r"[A-Za-z][A-Za-z'’-]*", text)
    sentences = max(1, len(re.findall(r"[.!?]+(?:\s|$)|\n\s*\n|\n\s*[-0-9]", text)))
    total = max(1, len(words))
    syl = sum(syllables(w) for w in words)
    return {"words": len(words), "per_sentence": total / sentences,
            "long_words": 100 * sum(1 for w in words if syllables(w) >= 3) / total,
            "ease": 206.835 - 1.015 * (total / sentences) - 84.6 * (syl / total)}   # Flesch reading ease: higher is easier


def ask(question: str, folder: Path, home: Path) -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    env["PLAIN_ANSWERS_HOME"] = str(home)
    for _ in range(2):   # a slow or broken connection gets one more try
        try:
            done = subprocess.run(["claude", "-p", "--model", MODEL, "--tools", ""], input=question, cwd=folder, env=env,
                                  capture_output=True, text=True, timeout=150)
        except subprocess.TimeoutExpired:
            continue
        if done.stdout.strip() and "API Error" not in done.stdout:
            return done.stdout.strip()
    sys.exit(f"Claude Code did not answer this question after two tries: {question}")


def main() -> None:
    work = Path(tempfile.mkdtemp(prefix="plain-answers-measure-"))
    plain, styled, home = work / "without", work / "with", work / "home"
    plain.mkdir()
    styled.mkdir()
    env = dict(os.environ, PLAIN_ANSWERS_HOME=str(home))
    tool = [sys.executable, str(HERE / "plain_answers.py")]
    subprocess.run([*tool, "setup", "--words", "2", "--length", "2", "--examples", "1", "--tables", "no"], env=env, check=True, capture_output=True)
    subprocess.run([*tool, "install"], cwd=styled, env=env, check=True, capture_output=True)

    with ThreadPoolExecutor(3) as pool:
        before = list(pool.map(lambda q: ask(q, plain, home), QUESTIONS))
        after = list(pool.map(lambda q: ask(q, styled, home), QUESTIONS))

    rows = [{"question": q, "without": {**score(b), "answer": b}, "with": {**score(a), "answer": a}}
            for q, b, a in zip(QUESTIONS, before, after)]
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "measure.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")

    def mean(side: str, key: str) -> float:
        return sum(r[side][key] for r in rows) / len(rows)

    lines = ["| | Without the tool | With the tool |", "|---|---|---|",
             f"| Words in an answer | {mean('without', 'words'):.0f} | {mean('with', 'words'):.0f} |",
             f"| Words in a sentence | {mean('without', 'per_sentence'):.0f} | {mean('with', 'per_sentence'):.0f} |",
             f"| Long words (3 or more sound parts) | {mean('without', 'long_words'):.0f}% | {mean('with', 'long_words'):.0f}% |",
             f"| Reading ease (0 to 100, higher is easier) | {mean('without', 'ease'):.0f} | {mean('with', 'ease'):.0f} |",
             "", "| Question | Words without | Words with | Ease without | Ease with |", "|---|---|---|---|---|"]
    lines += [f"| {r['question']} | {r['without']['words']} | {r['with']['words']} | {r['without']['ease']:.0f} | {r['with']['ease']:.0f} |"
              for r in rows]
    table = "\n".join(lines)
    (out / "measure.md").write_text(f"# Ten questions, without and with the tool\n\nModel: {MODEL}. Style used: very easy "
                                    f"words, short answers, an example when it helps.\n\n{table}\n")
    print(table)


if __name__ == "__main__":
    main()
