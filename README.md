# AI plain answers

Make an AI tool answer the way **you** understand best. It learns when you complain in the chat.

![The same question answered before and after: shorter, with easy words, and measured on ten questions](docs/before-after.png)

Works fully with **Claude Code**. For ChatGPT, Copilot and others it gives you text to paste.

## Make your own style

Everyone wants a different kind of answer. So you choose, once:

| You choose | Your options |
|---|---|
| How easy the words are | Normal · Easy · Very easy · Very easy with everyday comparisons |
| How long the answers are | Full detail · Normal · Short · Very short |
| Examples | Only when I ask · When they help · Always |
| Tables | Yes · No |
| Your first language | Optional. Hard words then also come in your language |

That is your style. The AI gets it with every message. You can change it any time.

## Install

You need Python 3.9 or newer and [Claude Code](https://code.claude.com/docs).

```bash
curl -O https://raw.githubusercontent.com/muhammadrao1988/ai-plain-answers/main/plain_answers.py
python3 plain_answers.py setup      # asks the five questions above
python3 plain_answers.py install    # turns it on for every project on your computer
```

Restart Claude Code. Then just talk.

No project folder is changed, so git sees nothing.

## It learns from you

When an answer does not work for you, say so in the chat. Your style changes by itself.

| You write | What changes |
|---|---|
| "too long", "to the point" | Shorter answers |
| "too hard", "I don't understand" | Easier words |
| "give me an example" | More examples |
| "explain more", "you cut important information" | More detail |

## It checks every answer

After each answer, plain code measures it. Too many words? A table too big? Short codes like "STG" with no
meaning? Then Claude must write it again, shorter. One time only.

Short must not mean less true. Some things are never cut: a warning, a risk, a number you need, a step you must
do, a source, and anything that failed or was not checked. If the answer cannot fit without them, it goes over
the limit. Source links are not counted as words.

Want your own limit? `python3 plain_answers.py setup --limit 400` sets it to 400 words.

## Does it work?

The same ten questions, asked to Claude Code without the tool and with it:

| | Without | With |
|---|---|---|
| Words in an answer | 254 | 175 |
| Long words | 15% | 7% |
| Reading ease (higher is easier) | 58 | 82 |

## Turn it off

```bash
python3 plain_answers.py uninstall   # off, your style is kept
python3 plain_answers.py remove      # removes everything
```

<details>
<summary>More: all commands, other AI tools, why I built it, how to change it</summary>

**All commands**

| Command | What it does |
|---|---|
| `setup` | Make or change your style |
| `show` | See your style as the AI gets it |
| `history` | What it learned from you, and when |
| `undo` | Take back the last change |
| `learn "too long"` | Teach it by hand |
| `check < answer.txt` | Check any text the way the tool checks an answer |
| `setup --check no` | Keep the style, switch the check off |
| `install --project` | Only for the project folder you are in (git will show the setting file) |
| `export chatgpt` / `copilot` / `agents` | Text to paste into ChatGPT, Copilot, or an `AGENTS.md` file |

**Why I built it**

English is not my first language. While building my projects with an AI, I kept writing "wording is hard" and
"what are you saying?". So I made rules for how it should talk to me. This tool does that for anyone.

My first version only asked for easy words. On real work I saw no change. I looked at one hard answer: the words
were easy, but it had 320 words and a table of 10 rows, and 7 rows only said "fixed". The problem was **too much
to read**. So the tool now says "give the count first, show only what needs the person", and checks each answer.

**Good to know**

- The learning and the check work in Claude Code, because it lets a tool run before each message and after each
  answer. ChatGPT and Copilot do not, so there you paste the style and update it by hand.
- Your style is kept in `~/.plain-answers/`. The tool sends nothing anywhere.
- A complaint is found by simple word patterns. A message longer than 25 words is treated as a task.
- If you ask for everything ("show me all rows", "in detail"), the check steps aside for that answer.
- When the check asks for a second try, the long first answer stays on the screen above the short one.
- Code and commands are never shortened.

**Change it**

| You want | Where in `plain_answers.py` |
|---|---|
| Complaints in your own language | Add your words to `SIGNALS` |
| Other limits for words and tables | `WORD_LIMIT`, `TABLE_ROWS`, `TABLE_COLUMNS` |
| A new thing to tune, like tone | Add a level list like `WORDS` and one line in `style` |

**Tests**

- `uv run --no-project --with pytest pytest -q` runs 38 tests without AI.
- `python3 measure.py` asks Claude Code the ten questions twice, about 5 minutes. All answers are in `results/`.
- "Reading ease" is the Flesch score, a common formula from sentence length and word length.
- Tested on a Mac.

</details>

Built by [Muhammad Rao](https://github.com/muhammadrao1988) with Claude Code. MIT licence.
