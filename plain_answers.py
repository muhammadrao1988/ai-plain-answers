#!/usr/bin/env python3
"""Plain answers: make an AI tool answer the way YOU understand best, and let it learn from your complaints.

You answer a few questions once. That becomes your answer style. In Claude Code the style is added to every
message you send. When you write "too long", "too hard" or "give an example" in the chat, the style changes by
itself, and the next answer is better.

One file, Python 3.9+, nothing to install.

    python3 plain_answers.py setup            answer a few questions, make your style
    python3 plain_answers.py install          turn it on for Claude Code, in every project on this computer
    python3 plain_answers.py uninstall        turn it off, keep your style
    python3 plain_answers.py remove           remove everything, also your style
    python3 plain_answers.py show             see your style as the AI gets it
    python3 plain_answers.py learn "too long" teach it by hand
    python3 plain_answers.py history          what it learned, and when
    python3 plain_answers.py undo             take back the last change
    python3 plain_answers.py export chatgpt   text to paste into ChatGPT, Copilot, or an AGENTS.md file
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import sys
from pathlib import Path

HOME = Path(os.environ.get("PLAIN_ANSWERS_HOME", Path.home() / ".plain-answers"))
PROFILE = HOME / "profile.json"

DEFAULT = {"words": 1, "length": 1, "examples": 1, "tables": False, "first_language": "", "check": True, "history": []}
LIMITS = {"words": (0, 3), "length": (0, 3), "examples": (0, 2)}

WORDS = ["Use normal words.",
         "Use easy, common words. If a technical word is needed, explain it in a few words the first time.",
         "Use very easy words, the kind a twelve-year-old knows. One idea in one sentence. Explain every "
         "technical word in a few easy words.",
         "Use very easy words, the kind a twelve-year-old knows. One idea in one sentence. Explain every "
         "technical word. Start a hard idea with a comparison from everyday life."]
LENGTH = ["Answer fully, with the details and the reasons.",
          "Keep the answer a normal length. Give the answer first, then the reasons.",
          "Keep the answer short. Give the answer in the first sentence. Add only what is needed to act on it.",
          "Keep the answer very short: a few sentences at most. The answer comes first. No introduction, no "
          "summary at the end, no extra options."]
EXAMPLES = ["Do not add examples unless asked.",
            "Add a short example when it makes the point clearer.",
            "Always give one short, concrete example."]

# What people write when an answer did not work for them, and what to change. English and Roman Urdu.
SIGNALS = [
    ("easier words", "words", +1,
     r"(too|very|so) (hard|difficult|complex|complicated|technical)|word(s|ing)? (is|are|was|were)? ?(too |very |so )?hard"
     r"|hard (words?|wording|language|to (understand|follow|read))|not (getting|understanding|clear)"
     r"|(don'?t|do not|didn'?t|did not|can'?t|cannot) (get|understand|follow)|what are you saying|confus"
     r"|(simple|simpler|easy|easier|plain) (words?|english|language|terms|way)|too much jargon|no jargon"
     r"|samajh (nahi|nhi|nahin)|mushkil|asan (alfaz|lafz|zaban)"),
    # "more detail" comes before "shorter": when a message fits both, losing information is the worse mistake.
    ("more detail", "length", -1,
     r"too (short|brief)|more details?|explain (it )?more|in detail|elaborate|tafseel"
     r"|miss(ing|es|ed)? (the |some |any |an? )?(important |key |useful |main )?(information|info|details?|things?|points?|facts?)"
     r"|(cut|cuts|cutting) (off|out)|left out|leav(e|es|ing) out|(important|key) (information|info|details?) (is|are|was|were) (missing|gone|lost|cut)"),
    ("shorter", "length", +1,
     r"too (long|lengthy|wordy)|too much (text|detail|words|information|writing)|(make|keep) it (short|shorter|brief)|\bshorter\b"
     r"|short answers?,? please|(want|need|give me|prefer)( a| the)? short answers?|to the point"
     r"|tl;?dr|less (text|detail|words)|mukhtasar"),
    ("fewer examples", "examples", -1, r"\bno examples?\b|without (an )?examples?|skip the examples?"),
    ("more examples", "examples", +1,
     r"(give|show|need|add|want|with)( me| us)?( an| a| some| one)? examples?|\bmisaal\b|\bmisal\b"),
    ("no tables", "tables", False, r"\bno tables?\b|without (a )?tables?"),
    ("use tables", "tables", True, r"\b(in|as|use|with) (a )?tables?\b"),
]
# The checker: how much one answer may hold, by the length the person chose (0 full detail ... 3 very short).
WORD_LIMIT = [None, 300, 150, 80]
TABLE_ROWS = [None, 8, 5, 4]
TABLE_COLUMNS = [None, 4, 3, 3]
CELL_WORDS = 12
KNOWN_CODES = set("API URL PDF AI OK ID CSV JSON HTML CSS SQL UI PR OS RAM USB GB MB KB TB FAQ CEO CTO HR IT TV USA UK EU "
                  "HTTP HTTPS SSH CPU GPU PC SMS DNS IP VPN XML YAML README TODO FYI PHP JS TS UTC AM PM NOT AND OR "
                  "NO YES ON OFF IF IS IN TO DO GO ME WE UP SO AS AT BY HE MY OF IT AN BE THE ALL NEW YOU FOR BUT".split())
WANTS_ALL = (r"in detail|more details?|full (list|detail|report|answer|table)|(list|show|give|table of|table with)( me)? (all|every|each|everything)"
             r"|one row (per|for) (each|every)?|complete list|whole (list|thing)|step by step|tafseel")
STATE = HOME / "state.json"

# "turn off the short answer plugin" talks about this tool. It is not a wish for shorter answers.
ABOUT_THE_TOOL = (r"\b(turn(ed|ing)? (it |this |that |the )?(off|on)|switch(ed|ing)? (it |this |that |the )?(off|on)|disable|enable"
                  r"|uninstall|install|remove|delete|stop|fix|bug)\b.*\b(plugin|tool|hook|checker|limit|plain answers?|short answers?)\b"
                  r"|\b(plugin|tool|hook|checker|plain answers?|short answers?)\b.*\b(turn(ed|ing)? (it )?(off|on)|disable|uninstall|remove|bug)\b")
# What must never be cut to make an answer shorter.
KEEP = ("Short does not mean less true. Never leave out a warning, a risk, a number the person needs, a step they "
        "must do, a source, or anything that failed or was not checked. Cut repeated words, side remarks and extra "
        "options instead.")
MAX_FEEDBACK_WORDS = 25   # a complaint is short; a long message is a task, even if it contains "simple" or "example"


def load() -> dict:
    if PROFILE.exists():
        try:
            return {**DEFAULT, **json.loads(PROFILE.read_text())}
        except json.JSONDecodeError:
            pass
    return json.loads(json.dumps(DEFAULT))


def save(profile: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    PROFILE.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n")


def style(profile: dict) -> str:
    """The style as plain instructions an AI tool can follow."""
    lines = ["How to answer this person:",
             "- " + WORDS[profile["words"]],
             "- " + LENGTH[profile["length"]],
             "- " + EXAMPLES[profile["examples"]],
             "- " + ("Use a small table when you compare things or list steps with details."
                     if profile["tables"] else "Use plain sentences and short lists. Avoid tables.")]
    if profile["length"] >= 2:
        lines += ["- Do not list everything. Say the result and the count first (\"7 of 10 are fixed\"). Then show "
                  "only the items that need the person. Offer the full list in one short line.",
                  f"- A table has at most {TABLE_ROWS[profile['length']]} rows and {TABLE_COLUMNS[profile['length']]} "
                  "columns, with one fact in each box.",
                  "- After the answer, add at most one extra part, and at most one question.",
                  "- " + KEEP]
    if profile["words"] >= 2:
        lines.append("- No short codes like \"STG\" or \"PRD\" without their meaning. Write the full words.")
    if profile.get("first_language"):
        lines.append(f"- Their first language is {profile['first_language']}. Write in the language they write in. "
                     f"When a word is hard, add the {profile['first_language']} word in brackets.")
    lines.append("- These rules are about how you write to the person. Code, commands and file contents stay correct "
                 "and complete.")
    return "\n".join(lines)


def find_signals(message: str) -> list[tuple[str, str, object]]:
    """Which complaints are in this message? Long messages are tasks, not complaints, and are skipped."""
    text = message.lower().strip()
    if not text or len(text.split()) > MAX_FEEDBACK_WORDS or re.search(ABOUT_THE_TOOL, text):
        return []
    found, used = [], set()
    for name, key, change, pattern in SIGNALS:
        if key not in used and re.search(pattern, text):
            found.append((name, key, change))
            used.add(key)
    return found


def learn(profile: dict, message: str) -> list[str]:
    """Change the style from a complaint. Returns what changed, in plain words."""
    changes = []
    for name, key, change in find_signals(message):
        before = profile[key]
        if isinstance(change, bool):
            after = change
        else:
            low, high = LIMITS[key]
            after = max(low, min(high, before + change))
        if after != before:
            profile[key] = after
            profile["history"].append({"when": datetime.datetime.now().isoformat(timespec="minutes"), "heard": " ".join(message.split())[:120],
                                       "change": name, "key": key, "from": before, "to": after})
            changes.append(name)
    return changes


def plain(answer: str) -> str:
    """The answer without code blocks and without its list of sources. Code is not something to shorten, and a
    source link is proof, not reading."""
    text = re.sub(r"```.*?```", " ", answer, flags=re.S)
    lines = [line for line in text.splitlines()
             if not re.fullmatch(r"\s*(?:[-*]\s*)?(?:\[[^\]]*\]\([^)]*\)|<?https?://\S+>?)\s*", line)
             and not re.fullmatch(r"\s*\**sources?:?\**:?\s*", line, flags=re.I)]
    return "\n".join(lines)


def tables(answer: str) -> list[tuple[int, int, int]]:
    """Every table in the answer as (rows, columns, most words in one box). Finds | tables and box-line tables."""
    found, block = [], []
    for line in plain(answer).splitlines() + [""]:
        text = line.strip()
        if text.startswith(("|", "│", "┌", "├", "└")):
            block.append(text)
            continue
        if block:
            rows = [r for r in block if r.startswith(("|", "│")) and not re.fullmatch(r"[|\s:-]+", r)]
            if any(r.startswith("│") for r in block):          # box tables: one row can take several lines
                count = sum(1 for r in block if r.startswith("├"))
            else:
                count = max(0, len(rows) - 1)                   # without the header row
            cells = [c.strip() for r in rows for c in re.split(r"[|│]", r.strip("|│"))]
            columns = max((len(re.split(r"[|│]", r.strip("|│"))) for r in rows), default=0)
            if count and columns:
                found.append((count, columns, max((len(c.split()) for c in cells), default=0)))
            block = []
    return found


def check(answer: str, profile: dict) -> list[str]:
    """Is this answer too much to read for this person? Returns the problems in plain words. Plain code, no AI."""
    level = profile["length"]
    if not profile.get("check", True) or level == 0:
        return []
    problems = []
    text = plain(answer)
    words = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", re.sub(r"[│├┤┌┐└┘┬┴┼─]", " ", text)))
    limit = profile.get("word_limit") or WORD_LIMIT[level]     # your own number wins over the level's number
    if words > limit * 1.2:
        problems.append(f"It has {words} words. This person wants at most about {limit}.")
    for rows, columns, cell in tables(answer):
        if rows > TABLE_ROWS[level] or columns > TABLE_COLUMNS[level]:
            problems.append(f"A table has {rows} rows and {columns} columns. The most is {TABLE_ROWS[level]} rows and "
                            f"{TABLE_COLUMNS[level]} columns. Show only the rows that need the person, and say the count of the rest.")
        elif cell > CELL_WORDS:
            problems.append(f"A table box holds {cell} words. Put one short fact in each box.")
    if profile["words"] >= 2:
        # a short code is 2 or 3 capital letters, or capitals with no vowel ("STG", "PRD"). A normal word written
        # in capitals ("FACT", "DAILY") is not a code.
        codes = sorted({c for c in re.findall(r"\b[A-Z]{2,5}\b", text) if c not in KNOWN_CODES
                        and (len(c) <= 3 or not re.search(r"[AEIOU]", c))
                        and not re.search(rf"\b{c}\b\s*\(", text) and not re.search(rf"\(\s*{c}\s*\)", text)})
        if len(codes) >= 2:
            problems.append(f"It uses short codes without their meaning: {', '.join(codes[:6])}. Write the full words.")
    return problems


def last_answer(event: dict) -> str:
    """The text of the answer Claude just gave. Claude Code gives it directly, or it is read from the session file."""
    if isinstance(event.get("last_assistant_message"), str):
        return event["last_assistant_message"]
    answer = ""
    try:
        for line in Path(event.get("transcript_path", "")).read_text().splitlines():
            entry = json.loads(line)
            content = entry.get("message", {}).get("content")
            if entry.get("type") == "user" and isinstance(content, str):
                answer = ""                                   # a new message from the person: start again
            elif entry.get("type") == "assistant" and isinstance(content, list):
                text = "\n".join(part.get("text", "") for part in content if part.get("type") == "text").strip()
                if text:
                    answer = text
    except (OSError, json.JSONDecodeError, AttributeError):
        return ""
    return answer


def stop_hook() -> None:
    """Runs when Claude has finished an answer. If the answer is too much to read, Claude must write it again,
    simpler. Only once: the second answer is always let through, so this can never go round in circles."""
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if event.get("stop_hook_active"):
        return
    try:
        if json.loads(STATE.read_text()).get("wants_all"):
            return                                            # the person asked for everything this time
    except (OSError, json.JSONDecodeError):
        pass
    problems = check(last_answer(event), load())
    if problems:
        print(json.dumps({"decision": "block", "reason":
              "Your answer is too much to read for this person:\n- " + "\n- ".join(problems)
              + "\nWrite the answer again, to replace the one above. Start it with the line \"Shorter:\". Say the "
                "result and the count first. Show only what needs the person. " + KEEP + " If the answer cannot "
                "fit without losing one of these, keep it and go over the limit. Do not say sorry and do not talk "
                "about this check."}))


def hook() -> None:
    """Runs before every message in Claude Code. Learns from the message, then gives Claude the current style."""
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        event = {}
    profile = load()
    prompt = str(event.get("prompt", ""))
    changes = learn(profile, prompt)
    if changes:
        save(profile)
    try:   # remember only one yes or no for the checker: did the person ask for everything this time?
        HOME.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({"wants_all": bool(re.search(WANTS_ALL, prompt.lower()))}))
    except OSError:
        pass
    print(style(profile))
    if changes:
        print(f"\nThe person just told you the last answer did not work for them ({', '.join(changes)}). The rules above "
              f"are already changed. Say in one short sentence that you will answer that way from now on, then give "
              f"the last answer again in the new style.")


def ask(question: str, options: list[str], default: int) -> int:
    print(f"\n{question}")
    for number, option in enumerate(options, 1):
        print(f"  {number}. {option}" + ("   (default)" if number - 1 == default else ""))
    answer = input("> ").strip()
    return int(answer) - 1 if answer.isdigit() and 1 <= int(answer) <= len(options) else default


def setup(args) -> None:
    profile = load()
    if args.words is None and args.length is None and args.examples is None and args.check is None and args.language is None and args.tables is None and args.limit is None and sys.stdin.isatty():
        print("A few questions. Press Enter to keep the default.")
        profile["words"] = ask("How easy should the words be?",
                               ["Normal", "Easy", "Very easy", "Very easy, with everyday comparisons"], 1)
        profile["length"] = ask("How long should answers be?", ["Full detail", "Normal", "Short", "Very short"], 1)
        profile["examples"] = ask("Examples?", ["Only when I ask", "When they help", "Always"], 1)
        profile["tables"] = ask("Tables?", ["No tables", "Tables are fine"], 0) == 1
        language = input("\nYour first language, if it is not the one you chat in (or Enter to skip)\n> ").strip()
        profile["first_language"] = language
    else:
        for key in ("words", "length", "examples"):
            if getattr(args, key) is not None:
                profile[key] = max(LIMITS[key][0], min(LIMITS[key][1], getattr(args, key)))
        if args.tables is not None:
            profile["tables"] = args.tables == "yes"
        if args.language is not None:
            profile["first_language"] = args.language
        if args.check is not None:
            profile["check"] = args.check == "yes"
        if args.limit is not None:                            # 0 takes your own number away again
            profile["word_limit"] = max(0, args.limit)
    save(profile)
    print(f"\nSaved in {PROFILE}\n\n{style(profile)}")


def settings_files() -> list[Path]:
    """The two places Claude Code reads settings from: your whole computer, and the folder you are in."""
    return [Path.home() / ".claude" / "settings.json", Path.cwd() / ".claude" / "settings.json"]


def install(project_only: bool) -> None:
    """Turn it on. By default for the whole computer, so no project folder is changed and git sees nothing."""
    settings_file = settings_files()[1 if project_only else 0]
    target = HOME / "plain_answers.py"
    HOME.mkdir(parents=True, exist_ok=True)
    if Path(__file__).resolve() != target.resolve():
        shutil.copy(Path(__file__).resolve(), target)
    settings = json.loads(settings_file.read_text()) if settings_file.exists() else {}
    for moment, command in (("UserPromptSubmit", "hook"), ("Stop", "stop-hook")):
        entries = settings.setdefault("hooks", {}).setdefault(moment, [])
        if not any("plain_answers.py" in json.dumps(entry) for entry in entries):
            entries.append({"hooks": [{"type": "command", "command": f'python3 "{target}" {command}'}]})
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(json.dumps(settings, indent=2) + "\n")
    if not PROFILE.exists():
        save(load())
    where = "this project folder only" if project_only else "every project on this computer"
    print(f"Turned on for {where}: {settings_file}\nRestart Claude Code. Change your style any time with: python3 {target} setup")


def turn_off() -> list[Path]:
    """Take our line out of Claude Code's settings, in both places. Other settings are kept."""
    changed = []
    for settings_file in settings_files():
        if not settings_file.exists():
            continue
        try:
            settings = json.loads(settings_file.read_text())
        except json.JSONDecodeError:
            continue
        found = False
        for moment in ("UserPromptSubmit", "Stop"):
            entries = settings.get("hooks", {}).get(moment, [])
            kept = [e for e in entries if "plain_answers.py" not in json.dumps(e)]
            if len(kept) == len(entries):
                continue
            found = True
            if kept:
                settings["hooks"][moment] = kept
            else:                               # leave no empty leftovers behind
                del settings["hooks"][moment]
        if not found:
            continue
        if not settings.get("hooks"):
            settings.pop("hooks", None)
        if settings:
            settings_file.write_text(json.dumps(settings, indent=2) + "\n")
        else:
            settings_file.unlink()
        changed.append(settings_file)
    return changed


def uninstall() -> None:
    """Turn it off. Your style and what it learned are kept, so you can turn it on again later."""
    changed = turn_off()
    for settings_file in changed:
        print(f"Turned off in {settings_file}")
    print("Your style is kept. To delete everything: python3 plain_answers.py remove" if changed else "It was not turned on here.")


def remove() -> None:
    """Remove everything: the line in Claude Code's settings, your style, what it learned, and the tool's copy."""
    for settings_file in turn_off():
        print(f"Turned off in {settings_file}")
    if HOME.exists():
        shutil.rmtree(HOME)
        print(f"Deleted {HOME} (your style, its history and the tool's copy)")
    print("Everything is removed. Restart Claude Code. If you turned it on in other project folders with "
          "`install --project`, run `remove` in each of those folders too.")


def export(tool: str) -> None:
    text = style(load())
    notes = {"chatgpt": "Paste this into ChatGPT: Settings, Personalization, Custom instructions, in the box about how "
                        "ChatGPT should respond.",
             "copilot": "Save this as .github/copilot-instructions.md in your project, or paste it into your personal "
                        "instructions on github.com.",
             "agents": "Add this to the AGENTS.md file in your project (read by Codex, Cursor and other coding agents).",
             "claude-md": "Add this to CLAUDE.md in your project. (With `install`, Claude Code gets it by itself and "
                          "also learns from your complaints.)"}
    print(f"{notes[tool]}\n\n{text}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Make an AI tool answer the way you understand best.")
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("setup", help="answer a few questions and make your style")
    s.add_argument("--words", type=int, help="0 normal, 1 easy, 2 very easy, 3 very easy with comparisons")
    s.add_argument("--length", type=int, help="0 full detail, 1 normal, 2 short, 3 very short")
    s.add_argument("--examples", type=int, help="0 only when asked, 1 when they help, 2 always")
    s.add_argument("--tables", choices=["yes", "no"])
    s.add_argument("--language", help="your first language, for example Urdu")
    s.add_argument("--limit", type=int, help="your own word limit for one answer, for example 400 (0 = use the level's limit)")
    s.add_argument("--check", choices=["yes", "no"], help="make Claude rewrite an answer that is too much to read (default yes)")
    i = sub.add_parser("install", help="turn it on for every project on this computer")
    i.add_argument("--project", action="store_true", help="only for the project folder you are in (the setting is then a file inside that project, which git can see)")
    i.add_argument("--global", dest="everywhere", action="store_true", help="the default; kept so older commands still work")
    sub.add_parser("uninstall", help="turn it off, keep your style")
    sub.add_parser("remove", help="remove everything, also your style")
    sub.add_parser("show", help="see your style as the AI gets it")
    sub.add_parser("learn", help="teach it by hand").add_argument("message")
    sub.add_parser("history", help="what it learned, and when")
    sub.add_parser("undo", help="take back the last change")
    sub.add_parser("export", help="text for other tools").add_argument("tool", choices=["chatgpt", "copilot", "agents", "claude-md"])
    sub.add_parser("hook", help="used by Claude Code, before each message")
    sub.add_parser("stop-hook", help="used by Claude Code, after each answer")
    c = sub.add_parser("check", help="check a text the way the tool checks an answer; reads the text from standard input")
    args = parser.parse_args()

    if args.command == "hook":
        hook()
    elif args.command == "stop-hook":
        stop_hook()
    elif args.command == "check":
        problems = check(sys.stdin.read(), load())
        print("\n".join(f"- {problem}" for problem in problems) if problems else "This answer is fine for your style.")
    elif args.command == "setup":
        setup(args)
    elif args.command == "install":
        install(args.project)
    elif args.command == "uninstall":
        uninstall()
    elif args.command == "remove":
        remove()
    elif args.command == "show":
        print(style(load()))
    elif args.command == "export":
        export(args.tool)
    elif args.command == "learn":
        profile = load()
        changes = learn(profile, args.message)
        save(profile)
        print(("Changed: " + ", ".join(changes) if changes else "Nothing changed. I did not hear a complaint in that.")
              + "\n\n" + style(profile))
    elif args.command == "history":
        history = load()["history"]
        for item in history:
            print(f"{item['when']}  \"{item['heard']}\"  ->  {item['change']}")
        if not history:
            print("Nothing learned yet.")
    elif args.command == "undo":
        profile = load()
        if not profile["history"]:
            print("Nothing to take back.")
            return
        last = profile["history"].pop()
        profile[last["key"]] = last["from"]
        save(profile)
        print(f"Took back: {last['change']}\n\n{style(profile)}")


if __name__ == "__main__":
    main()
