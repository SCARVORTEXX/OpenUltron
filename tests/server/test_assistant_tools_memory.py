"""Regression tests for Ultron's explicit persistent-memory tools."""

from __future__ import annotations

from ultron.server import assistant_tools, ultron_safety


def _use_temp_db(monkeypatch, tmp_path):
    monkeypatch.setattr(ultron_safety, "DB_PATH", tmp_path / "ultron.db")


def test_recall_requires_an_explicit_user_request(monkeypatch, tmp_path):
    _use_temp_db(monkeypatch, tmp_path)
    with ultron_safety._lock, ultron_safety.db() as con:
        con.execute(
            "INSERT INTO memory (fact, ts) VALUES (?, ?)",
            ("User prefers concise answers", 1.0),
        )

    denied = assistant_tools.run("recall", {}, "Summarize this webpage.")
    unrelated = assistant_tools.run(
        "recall", {}, "Explain memory management in Python."
    )
    allowed = assistant_tools.run("recall", {}, "What do you remember about me?")

    assert isinstance(denied, str)
    assert "Only read saved memories" in denied
    assert "Only read saved memories" in unrelated
    assert allowed == {"remembered": ["User prefers concise answers"]}


def test_forget_treats_like_wildcards_as_literal_text(monkeypatch, tmp_path):
    _use_temp_db(monkeypatch, tmp_path)
    with ultron_safety._lock, ultron_safety.db() as con:
        con.executemany(
            "INSERT INTO memory (fact, ts) VALUES (?, ?)",
            [
                ("User prefers 100% completion", 1.0),
                ("User prefers concise answers", 2.0),
            ],
        )

    result = assistant_tools.run("forget", {"fact": "%"}, "Forget the percent fact.")

    assert result == "Forgot 1 thing(s)."
    assert assistant_tools.memory_facts(200) == ["User prefers concise answers"]
