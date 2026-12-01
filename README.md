# AI plain answers

Make an AI tool answer the way **you** understand best. And when you complain in the chat, it learns.

![The same question answered before and after: shorter, with easy words, and measured on ten questions](docs/before-after.png)

## What this is

A small tool, one file. It works fully with **Claude Code** today. For ChatGPT, Copilot and other tools it gives
you ready text to paste.

It is a starting idea you can build on, not a big product.

## The problem

Many people use AI every day and still cannot follow what it writes.

- The answer is too long, and the point is at the end.
- The words are hard, most of all when English is not your first language.
- One person wants only the point. Another wants an example every time. The AI gives everyone the same thing.

I know this problem well. English is not my first language, and while building my projects with an AI I kept
writing "wording is hard" and "what are you saying?". So I made rules for how it should talk to me. This tool
does that for anyone.

## What this tool does

1. **You answer a few questions.** How easy should the words be? How long should answers be? Examples? Tables?
   What is your first language?
2. **That becomes your own answer style.** It is saved on your computer.
3. **The AI gets your style with every message.** You do nothing.
4. **It learns from you.** Write "too long", "too hard" or "give an example" in the chat. Your style changes by
   itself, and the next answer is better.
5. **It checks the answer.** When Claude finishes, plain code measures the answer. Too many words? A table too big
   for the screen? Short codes like "STG" with no meaning? Then Claude must write it again, shorter. One time only.

## What you get

Your style, in plain words. This is what the AI is told:

```
How to answer this person:
- Use very easy words, the kind a twelve-year-old knows. One idea in one sentence. Explain every technical word
  in a few easy words.
- Keep the answer short. Give the answer in the first sentence. Add only what is needed to act on it.
- Add a short example when it makes the point clearer.
- Use plain sentences and short lists. Avoid tables.
- Their first language is Urdu. Write in the language they write in. When a word is hard, add the Urdu word in brackets.
```

And it shows you what it learned from you:

```
$ python3 plain_answers.py history
2026-11-27T18:04  "too long"  ->  shorter
2026-11-27T18:10  "wording is hard"  ->  easier words
```

## What I found

I asked a real Claude Code agent the same ten everyday questions twice: without the tool, and with it.

| | Without the tool | With the tool |
|---|---|---|
| Words in an answer | 254 | 175 |
| Long words (3 or more sound parts) | 15% | 7% |
| Reading ease (0 to 100, higher is easier) | 58 | 82 |

Every one of the ten answers got shorter and easier. The numbers for each question, and all twenty answers, are in
[`results/`](results/).

Then I tested the learning. I wrote only "too long" in the chat. The agent said "Got it, I'll keep my answers
short from now on", and the same question came back with 176 words, down from 227.

## Easy words are not enough

My first version only told the AI to use easy words. Then I used it on real work and saw no real change.

So I looked at one answer that was hard for me. The words were easy. The sentences were short. But it had 320
words and a table with 10 rows, and 7 of those rows only said "fixed". I had asked one thing: is it all fixed?

The problem was not hard words. It was **too much to read**. So the tool now has rules for that:

| Rule | Example |
|---|---|
| Say the count first, then show only what needs you | "9 of 12 are fixed. These 3 still need work:" |
| Small tables | At most 5 rows and 3 columns for a "short" style |
| One fact in one box | Not four results in one table cell |
| No short codes without meaning | "staging", not "STG" |

And a note is not enough either, because nobody has to follow a note. So after every answer, plain code checks
these rules. If the answer breaks one, Claude writes it again, starting with "Shorter:".

A test with a made-up list of 12 tasks and the question "Are all the tasks fixed?" gave this:

```
No, not all are fixed. 9 of the 12 tasks are fixed.

These 3 still need work:

| Task | What it is | What is missing |
|---|---|---|
| 3 | Search is slow with more than 1000 rows | Not started. It needs Sam from the data team. |
| 5 | Password reset email goes to spam | Waiting for the email company to reply. |
| 9 | Mobile menu does not close after a tap | Fixed, but nobody has tested it yet. |

Do you want the full list of all 12 tasks?
```

If you ask for everything ("show me all rows", "in detail"), the check steps aside for that answer.

## How to use it

You need Python 3.9 or newer (already on a Mac) and [Claude Code](https://code.claude.com/docs).

### Step 1: Get the file

```bash
curl -O https://raw.githubusercontent.com/muhammadrao1988/ai-plain-answers/main/plain_answers.py
```

### Step 2: Make your style

```bash
python3 plain_answers.py setup
```

It asks five short questions. Press Enter to keep a default.

### Step 3: Turn it on

```bash
python3 plain_answers.py install
```

This turns it on for **every project on your computer**. It adds two lines to Claude Code's own settings in
your home folder: one runs before each message, one after each answer. No project folder is touched, so git sees nothing and your team is not affected.

Only want it in one project? Run `python3 plain_answers.py install --project` inside that project. Then the
setting is a file in the project (`.claude/settings.json`), and git will show it.

### Step 4: Restart Claude Code, and just talk

When an answer does not work for you, say so in your own words:

| You write | What changes |
|---|---|
| "too long", "to the point", "shorter" | Shorter answers |
| "too hard", "wording is hard", "I don't understand", "samajh nahi" | Easier words |
| "give me an example" | More examples |
| "explain more", "too short" | More detail |
| "put it in a table", "no tables" | Tables on or off |

To take back the last change: `python3 plain_answers.py undo`

To check any text yourself: `python3 plain_answers.py check < answer.txt`

To switch the check off and keep only the note: `python3 plain_answers.py setup --check no`

### Turn it off, or remove it completely

```bash
python3 plain_answers.py uninstall   # turn it off, keep your style for later
python3 plain_answers.py remove      # remove everything: the setting, your style, what it learned
```

After `remove`, nothing of this tool is left on your computer.

### Other AI tools

```bash
python3 plain_answers.py export chatgpt     # text to paste into ChatGPT's custom instructions
python3 plain_answers.py export copilot     # for GitHub Copilot
python3 plain_answers.py export agents      # for an AGENTS.md file (Codex, Cursor and others)
```

## Take it further

| You want | Where to change it in `plain_answers.py` |
|---|---|
| Complaints in your own language | Add your words to `SIGNALS` |
| New things to tune, like tone or "always show the command" | Add a level list like `WORDS` and one line in `style` |
| Learning inside another tool | Call `plain_answers.py hook` from that tool's own "before each message" step, if it has one |
| A different test | Change the questions in `measure.py` |

## Good to know

The learning works in Claude Code, because Claude Code lets a tool read each message before it is sent. ChatGPT
and Copilot do not, so there you paste the style and update it by hand.

<details>
<summary>More details: where things are kept, the test, turning it off</summary>

- Your style is kept in `~/.plain-answers/profile.json`. Nothing is sent anywhere by this tool.
- A complaint is found by simple word patterns, in English and Roman Urdu. A message longer than 25 words is
  treated as a task and never changes your style.
- The style is about how the AI writes to you. Code and commands stay complete and correct.
- Run the tests: `uv run --no-project --with pytest pytest -q` (38 tests, no AI).
- Run the measurement yourself: `python3 measure.py` (asks Claude Code twenty times, about 5 minutes).
- "Reading ease" is the Flesch score, a common formula from sentence length and word length.
- One question in my first test made the agent hang, so I replaced it. The ten in the table are the ones in
  `measure.py`.
- Tested on a Mac.

</details>

Built by [Muhammad Rao](https://github.com/muhammadrao1988) with Claude Code. MIT licence.
