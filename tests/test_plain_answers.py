"""Tests for plain answers. No AI is used; each test has its own empty home folder."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "plain_answers.py"
sys.path.insert(0, str(SCRIPT.parent))
import plain_answers as pa  # noqa: E402


@pytest.fixture(autouse=True)
def own_home(tmp_path, monkeypatch):
    monkeypatch.setattr(pa, "HOME", tmp_path / "home")
    monkeypatch.setattr(pa, "PROFILE", tmp_path / "home" / "profile.json")


def names(message):
    return [name for name, _, _ in pa.find_signals(message)]


@pytest.mark.parametrize("message", ["wording is hard", "what are you saying i am not getting", "too hard",
                                     "I don't understand", "use simple words please", "samajh nahi aya", "too much jargon"])
def test_hears_that_the_words_were_too_hard(message):
    assert names(message) == ["easier words"]


@pytest.mark.parametrize("message", ["too long", "make it shorter", "to the point please", "tl;dr"])
def test_hears_that_the_answer_was_too_long(message):
    assert names(message) == ["shorter"]


def test_hears_a_wish_for_examples_and_for_more_detail():
    assert names("give me an example") == ["more examples"]
    assert names("explain more") == ["more detail"]
    assert names("no examples please") == ["fewer examples"]
    assert names("put it in a table") == ["use tables"]


def test_hears_two_complaints_in_one_message():
    assert names("too long and too hard") == ["easier words", "shorter"]


@pytest.mark.parametrize("message", [
    "Refactor the checkout module so the tax code is simpler and add an example test for the rounding case, then run "
    "all tests and tell me which ones fail and why, and keep the public names as they are please",
    "fix the login bug", "thanks, that works", "run the tests", ""])
def test_a_task_is_not_a_complaint(message):
    assert names(message) == []


def test_learning_changes_the_style_and_remembers_why():
    profile = pa.load()
    assert pa.learn(profile, "too long") == ["shorter"]
    assert profile["length"] == 2 and profile["history"][0]["heard"] == "too long"
    assert "Keep the answer short" in pa.style(profile)


def test_levels_stop_at_the_easiest_and_do_not_log_a_change_that_did_nothing():
    profile = pa.load()
    for _ in range(6):
        pa.learn(profile, "too hard")
    assert profile["words"] == 3 and len(profile["history"]) == 2


def test_style_mentions_the_first_language():
    profile = {**pa.load(), "first_language": "Urdu"}
    assert "add the Urdu word in brackets" in pa.style(profile)


def run(*args, stdin="", home):
    return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True,
                          env={"PLAIN_ANSWERS_HOME": str(home), "PATH": "/usr/bin:/bin", "HOME": str(home)})


def test_hook_gives_the_style_and_learns_from_the_message(tmp_path):
    first = run("hook", stdin=json.dumps({"prompt": "how do I undo a commit?"}), home=tmp_path)
    assert first.returncode == 0 and "How to answer this person" in first.stdout and "just told you" not in first.stdout
    second = run("hook", stdin=json.dumps({"prompt": "too long"}), home=tmp_path)
    assert "Keep the answer short" in second.stdout and "just told you" in second.stdout
    third = run("hook", stdin=json.dumps({"prompt": "how do I undo a commit?"}), home=tmp_path)
    assert "Keep the answer short" in third.stdout          # it stays learned


def test_undo_takes_back_the_last_change(tmp_path):
    run("learn", "too long", home=tmp_path)
    assert "Took back: shorter" in run("undo", home=tmp_path).stdout
    assert "Keep the answer a normal length" in run("show", home=tmp_path).stdout


def tool(*args, cwd, tmp_path):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True, text=True,
                          env={"PLAIN_ANSWERS_HOME": str(tmp_path / "home"), "PATH": "/usr/bin:/bin", "HOME": str(tmp_path)})


def test_install_is_for_the_whole_computer_and_leaves_the_project_untouched(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    for _ in range(2):   # installing twice must not add it twice
        tool("install", cwd=project, tmp_path=tmp_path)
    settings = json.loads((tmp_path / ".claude" / "settings.json").read_text())
    assert len(settings["hooks"]["UserPromptSubmit"]) == 1
    assert list(project.iterdir()) == []                    # nothing for git to see
    assert (tmp_path / "home" / "plain_answers.py").exists()


def test_install_for_one_project_keeps_that_projects_other_settings(tmp_path):
    project = tmp_path / "project"
    (project / ".claude").mkdir(parents=True)
    (project / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"allow": ["Read"]}}))
    tool("install", "--project", cwd=project, tmp_path=tmp_path)
    settings = json.loads((project / ".claude" / "settings.json").read_text())
    assert settings["permissions"] == {"allow": ["Read"]} and len(settings["hooks"]["UserPromptSubmit"]) == 1
    assert not (tmp_path / ".claude" / "settings.json").exists()


def test_uninstall_turns_it_off_everywhere_but_keeps_the_style(tmp_path):
    project = tmp_path / "project"
    (project / ".claude").mkdir(parents=True)
    (project / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"allow": ["Read"]}}))
    tool("install", cwd=project, tmp_path=tmp_path)
    tool("install", "--project", cwd=project, tmp_path=tmp_path)
    tool("learn", "too long", cwd=project, tmp_path=tmp_path)
    tool("uninstall", cwd=project, tmp_path=tmp_path)
    assert json.loads((project / ".claude" / "settings.json").read_text()) == {"permissions": {"allow": ["Read"]}}
    assert not (tmp_path / ".claude" / "settings.json").exists()      # it held only our line, so the file is gone
    assert "Keep the answer short" in tool("show", cwd=project, tmp_path=tmp_path).stdout


def test_remove_leaves_nothing_behind(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "settings.json").write_text(json.dumps({"model": "sonnet", "hooks": {"Stop": [{"hooks": []}]}}))
    tool("install", cwd=project, tmp_path=tmp_path)
    tool("learn", "too hard", cwd=project, tmp_path=tmp_path)
    result = tool("remove", cwd=project, tmp_path=tmp_path)
    assert "Everything is removed" in result.stdout
    assert not (tmp_path / "home").exists()
    assert json.loads((tmp_path / ".claude" / "settings.json").read_text()) == {"model": "sonnet", "hooks": {"Stop": [{"hooks": []}]}}


def test_broken_hook_input_still_gives_the_style(tmp_path):
    result = run("hook", stdin="not json", home=tmp_path)
    assert result.returncode == 0 and "How to answer this person" in result.stdout


# ---------- the checker: is one answer too much to read? ----------

SHORT = {**pa.DEFAULT, "words": 2, "length": 2}
BIG_TABLE = "All 10 are in the list.\n\n| Row | Item | Fixed? | Note |\n|---|---|---|---|\n" + "".join(
    f"| {n} | Thing number {n} | Yes | Done and tested |\n" for n in range(1, 11))
SMALL = ("Yes, all 10 are in the list. 7 are fixed. 3 still need someone:\n\n| Row | What is open | Who |\n|---|---|---|\n"
         "| 3 | The reply | Sam |\n| 8 | The button name | Sam |\n| 11 | A question | Waiting |\n\nShall I write the text?")


def test_a_short_answer_with_a_small_table_passes():
    assert pa.check(SMALL, SHORT) == []


def test_a_table_with_too_many_rows_and_columns_is_caught():
    problems = pa.check(BIG_TABLE, SHORT)
    assert len(problems) == 1 and "10 rows and 4 columns" in problems[0]


def test_a_box_line_table_is_measured_too():
    box = "┌───┬───┬───┬───┐\n│ A │ B │ C │ D │\n" + "".join("├───┼───┼───┼───┤\n│ 1 │ long text here │ x │ y │\n│   │ more text      │   │   │\n" for _ in range(7)) + "└───┴───┴───┴───┘"
    assert pa.tables(box)[0][:2] == (7, 4)
    assert pa.check(box, SHORT)


def test_too_many_words_is_caught_but_code_does_not_count():
    long_text = " ".join(["This is one more plain sentence for you."] * 40)
    assert "words" in pa.check(long_text, SHORT)[0]
    code = "Here is the file.\n```python\n" + "\n".join(f"value_{n} = {n}  # a long line of code number {n}" for n in range(80)) + "\n```"
    assert pa.check(code, SHORT) == []


def test_short_codes_without_meaning_are_caught_and_explained_ones_pass():
    assert "STG" in pa.check("It is fixed on STG. The PRD column stays empty.", SHORT)[0]
    assert pa.check("It is fixed on staging (STG). The production (PRD) column stays empty.", SHORT) == []
    assert pa.check("Call the API and save the JSON as a CSV file.", SHORT) == []
    assert pa.check("The banner shows the name FACT BITE DAILY in big letters. DO NOT miss it.", SHORT) == []


def test_the_checker_is_off_for_full_detail_and_when_switched_off():
    assert pa.check(BIG_TABLE, {**SHORT, "length": 0}) == []
    assert pa.check(BIG_TABLE, {**SHORT, "check": False}) == []


def stop(event, home):
    return run("stop-hook", stdin=json.dumps(event), home=home)


def session_file(tmp_path, answer):
    path = tmp_path / "session.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in [
        {"type": "user", "message": {"role": "user", "content": "are they fixed?"}},
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Read", "input": {}}]}},
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "..."}]}},
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": answer}]}}]))
    return str(path)


def test_after_a_heavy_answer_claude_is_told_to_write_it_again(tmp_path):
    run("setup", "--words", "2", "--length", "2", home=tmp_path)
    result = stop({"transcript_path": session_file(tmp_path, BIG_TABLE), "stop_hook_active": False}, tmp_path)
    decision = json.loads(result.stdout)
    assert decision["decision"] == "block" and "10 rows" in decision["reason"] and "Shorter:" in decision["reason"]


def test_a_good_answer_and_a_second_try_are_let_through(tmp_path):
    run("setup", "--words", "2", "--length", "2", home=tmp_path)
    assert stop({"transcript_path": session_file(tmp_path, SMALL), "stop_hook_active": False}, tmp_path).stdout == ""
    assert stop({"transcript_path": session_file(tmp_path, BIG_TABLE), "stop_hook_active": True}, tmp_path).stdout == ""


def test_when_the_person_asks_for_everything_the_answer_is_not_cut(tmp_path):
    run("setup", "--words", "2", "--length", "2", home=tmp_path)
    run("hook", stdin=json.dumps({"prompt": "show me all rows in detail"}), home=tmp_path)
    assert stop({"transcript_path": session_file(tmp_path, BIG_TABLE), "stop_hook_active": False}, tmp_path).stdout == ""
    run("hook", stdin=json.dumps({"prompt": "are they fixed?"}), home=tmp_path)
    assert stop({"transcript_path": session_file(tmp_path, BIG_TABLE), "stop_hook_active": False}, tmp_path).stdout != ""


def test_install_adds_the_checker_and_remove_takes_both_out(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    tool("install", cwd=project, tmp_path=tmp_path)
    hooks = json.loads((tmp_path / ".claude" / "settings.json").read_text())["hooks"]
    assert set(hooks) == {"UserPromptSubmit", "Stop"} and "stop-hook" in json.dumps(hooks["Stop"])
    tool("remove", cwd=project, tmp_path=tmp_path)
    assert not (tmp_path / ".claude" / "settings.json").exists()


# --- 2026-12-03: the tool must not hear itself, and must not cut what matters ---

@pytest.mark.parametrize("message", ["turn off short answer plugin", "please disable the plain answers tool",
                                     "uninstall the short answer hook", "there is a bug in the short answer tool"])
def test_talking_about_the_tool_is_not_a_complaint(message):
    assert names(message) == []


@pytest.mark.parametrize("message", ["it is missing the important information", "you cut off important details",
                                     "some key points were left out", "it cuts off the things i need"])
def test_lost_information_asks_for_more_detail(message):
    assert names(message) == ["more detail"]


def test_lost_information_wins_over_shorter():
    assert names("it is missing important information, not too long") == ["more detail"]


def test_short_answer_request_still_heard():
    assert names("short answer please") == ["shorter"]
    assert names("i want a short answer") == ["shorter"]


def test_style_says_what_must_stay():
    profile = {**pa.DEFAULT, "length": 3}
    assert "Never leave out a warning" in pa.style(profile)
    assert "Never leave out a warning" not in pa.style({**pa.DEFAULT, "length": 1})


def test_sources_are_not_counted():
    profile = {**pa.DEFAULT, "length": 3}
    body = " ".join(["word"] * 80)
    sources = "\n\nSources:\n" + "\n".join(f"- [A long title about a thing number {i}](https://example.com/{i})" for i in range(12))
    assert pa.check(body + sources, profile) == []
    assert pa.check(body + " " + " ".join(["word"] * 40), profile) != []


def test_rewrite_message_protects_important_facts(tmp_path):
    (tmp_path / "profile.json").write_text(json.dumps({**pa.DEFAULT, "length": 3}))
    event = json.dumps({"last_assistant_message": " ".join(["word"] * 200)})
    reason = json.loads(run("stop-hook", home=tmp_path, stdin=event).stdout)["reason"]
    assert "Never leave out a warning" in reason and "go over the limit" in reason


def test_own_word_limit_wins(tmp_path):
    profile = {**pa.DEFAULT, "length": 2, "word_limit": 400}
    assert pa.check(" ".join(["word"] * 380), profile) == []
    assert pa.check(" ".join(["word"] * 600), profile) != []
    assert pa.check(" ".join(["word"] * 380), {**pa.DEFAULT, "length": 2}) != []
    run("setup", "--limit", "400", home=tmp_path)
    assert json.loads((tmp_path / "profile.json").read_text())["word_limit"] == 400
