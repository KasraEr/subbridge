"""Prompts for the language model and parsing of its answers. The same text works in a chat window
(manual mode) and through an API."""
from __future__ import annotations

import re

from .languages import name

QUOTE_RE = re.compile(r"⟦Q:([^⟧]*)⟧")
LINE_RE = re.compile(r"^\s*(\d+)\s*[|｜]\s?(.*)$")

QUOTE_RULE = """QUOTED PASSAGES: when a line contains a word-for-word reading of a passage from a published text
(a book, a law, a classic text...) presented as that text itself, do NOT translate the quoted words.
Put the marker ⟦Q:REF⟧ in their place, where REF identifies the passage if you can tell it (a chapter/section
number, an article, a title), otherwise ⟦Q:?⟧. For numbered texts write REF as chapter:section, or
chapter:first-last for several consecutive sections (e.g. ⟦Q:39:1-3⟧), and include only the sections that are
actually read. Use the same REF on every line of the same passage.
Translate any other words on that line normally.
Do not use the marker for paraphrases, summaries, explanations or mere references to a passage
(the speaker's own words): translate those normally.
EXCEPTION: when the speaker reads someone else's translation of a passage in order to criticise or compare it,
translate it exactly as it is read."""


def system_prompt(target: str, rules: list[str], protect_quotes: bool) -> str:
    r = "\n".join(f"- {x}" for x in rules)
    parts = [
        f"You translate video subtitles into {name(target)}.",
        "Input lines look like  N|text  where N is the subtitle number.",
        f"Reply with exactly one line per input line, in the same order:  N|{name(target)} translation",
        "Never merge, split, skip or renumber lines. No commentary, no code fences, nothing else.",
        "The source was produced by speech recognition: silently fix obvious mishearings from context.",
        "Translation rules from the user (follow them strictly):\n" + (r or "- (none)"),
    ]
    if protect_quotes:
        parts.append(QUOTE_RULE)
    return "\n\n".join(parts)


def user_prompt(items: list[tuple[int, str]], context: list[tuple[int, str, str]] | None = None,
                title: str = "") -> str:
    out = []
    if title:
        out.append(f"Video title: {title}")
    if context:
        out.append("Previous lines, for context only (already translated, do not repeat them):")
        out += [f"{n}|{s}  =>  {t}" for n, s, t in context]
    out.append("Translate these lines:")
    out += [f"{n}|{t.replace(chr(10), ' ')}" for n, t in items]
    return "\n".join(out)


def manual_prompt(system: str, user: str, part: int, parts: int) -> str:
    """One self-contained message to paste into a chat (Claude, ChatGPT, Gemini...)."""
    head = f"[SubBridge - part {part} of {parts}]\n" if parts > 1 else ""
    return f"{head}{system}\n\n---\n\n{user}\n\nRemember: reply with only the N|translation lines."


def parse_lines(text: str) -> dict[int, str]:
    text = re.sub(r"```[a-zA-Z]*", "", text)
    out: dict[int, str] = {}
    for line in text.splitlines():
        m = LINE_RE.match(line)
        if m:
            out[int(m.group(1))] = m.group(2).strip()
    return out


def quote_prompt(target: str, rules: list[str], quote_ref: str, official: str,
                 lines: list[tuple[int, str, str]]) -> str:
    """Asks the model to spread an official translation of a quoted passage over the subtitle lines that hold it."""
    r = "\n".join(f"- {x}" for x in rules)
    body = "\n".join(f"{n}|SOURCE: {s}\n{n}|CURRENT: {t}" for n, s, t in lines)
    return f"""Some {name(target)} subtitle lines contain the marker ⟦Q:{quote_ref}⟧ where a passage is read word for word.
Here is the official {name(target)} translation of that passage, supplied by the user:

<<<
{official.strip()}
>>>

Rewrite each line below so the marker is replaced by the matching part of the official translation.
Use the official wording exactly (do not rephrase it), split it across the lines so each line matches what
is heard in its SOURCE line, keep the non-quoted words of CURRENT, and leave out parts of the official
text that are not read. Footnotes or headings in the official text are only for reference unless the
speaker reads them.
User rules:
{r or '- (none)'}

Lines:
{body}

Reply with only  N|final line  for every line above, in order."""
