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


def test_install_adds_one_hook_and_keeps_other_settings(tmp_path):
    project = tmp_path / "project"
    (project / ".claude").mkdir(parents=True)
    (project / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"allow": ["Read"]}}))
    for _ in range(2):   # installing twice must not add it twice
        subprocess.run([sys.executable, str(SCRIPT), "install"], cwd=project, capture_output=True, text=True,
                       env={"PLAIN_ANSWERS_HOME": str(tmp_path / "home"), "PATH": "/usr/bin:/bin", "HOME": str(tmp_path)})
    settings = json.loads((project / ".claude" / "settings.json").read_text())
    assert settings["permissions"] == {"allow": ["Read"]}
    assert len(settings["hooks"]["UserPromptSubmit"]) == 1
    assert (tmp_path / "home" / "plain_answers.py").exists()


def test_broken_hook_input_still_gives_the_style(tmp_path):
    result = run("hook", stdin="not json", home=tmp_path)
    assert result.returncode == 0 and "How to answer this person" in result.stdout
