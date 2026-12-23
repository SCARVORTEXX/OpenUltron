"""Tests for the selectable self-development coding backend."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from ultron.server import self_dev


def test_self_dev_uses_opencode_plan_mode_for_read_only_steps(monkeypatch, tmp_path):
    monkeypatch.setattr(self_dev, "DEV_BACKEND", "opencode")
    monkeypatch.setattr(self_dev, "_job", {"dir": tmp_path})
    monkeypatch.setenv("OMNIROUTE_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_API_KEY", "private-openai-key")
    monkeypatch.setenv("GITHUB_TOKEN", "private-github-token")
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    result = SimpleNamespace(content="Plan ready.", metadata={})

    with patch("ultron.agents.opencode.OpenCodeAgent") as agent_cls:
        agent_cls.return_value.run.return_value = result
        actual = self_dev._agent_run(
            "Plan this change",
            "qwen-coder",
            "Read,Grep,Glob",
            "Read,Grep,Glob",
            600,
            "Project rules",
        )

    assert actual == "Plan ready."
    assert agent_cls.call_args.kwargs["agent"] == "plan"
    assert agent_cls.call_args.kwargs["workspace"] == str(tmp_path)
    assert agent_cls.call_args.kwargs["provider_base_url"].endswith("/v1")
    server_env = agent_cls.call_args.kwargs["server_env"]
    assert "OPENAI_API_KEY" not in server_env
    assert "GITHUB_TOKEN" not in server_env
    assert server_env["APPDATA"] == str(tmp_path / "AppData")
    assert agent_cls.call_args.kwargs["api_key"] == "omniroute"
    agent_cls.return_value.run.assert_called_once_with(
        "Plan this change\n\nProject instructions (follow these):\nProject rules"
    )
    agent_cls.return_value.close.assert_called_once()


def test_self_dev_uses_opencode_build_mode_for_coding_steps(monkeypatch, tmp_path):
    monkeypatch.setattr(self_dev, "DEV_BACKEND", "opencode")
    monkeypatch.setattr(self_dev, "_job", {"dir": tmp_path})
    with patch("ultron.agents.opencode.OpenCodeAgent") as agent_cls:
        agent_cls.return_value.run.return_value = SimpleNamespace(
            content="Implemented.", metadata={}
        )
        self_dev._agent_run(
            "Implement the feature",
            "qwen-coder",
            "Read,Edit,Write,Bash",
            "Read,Edit,Write,Bash",
            900,
            "Project rules",
        )

    assert agent_cls.call_args.kwargs["agent"] == "build"


def test_self_dev_keeps_claude_code_as_an_explicit_fallback(monkeypatch):
    monkeypatch.setattr(self_dev, "DEV_BACKEND", "claude_code")
    with patch.object(self_dev, "_claude", return_value="Claude result") as claude:
        result = self_dev._agent_run(
            "Prompt", "model", "Read", "Read", 60, "rules"
        )

    assert result == "Claude result"
    claude.assert_called_once_with("Prompt", "model", "Read", "Read", 60, "rules")


def test_self_dev_rejects_unknown_backend(monkeypatch, tmp_path):
    monkeypatch.setattr(self_dev, "DEV_BACKEND", "unknown")
    monkeypatch.setattr(self_dev, "_job", {"dir": tmp_path})
    with pytest.raises(RuntimeError, match="ULTRON_DEV_BACKEND"):
        self_dev._agent_run("Prompt", "model", "Read", "Read", 60, "rules")

def test_self_dev_review_uses_configured_backend_in_read_only_mode(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(self_dev, "_job", {"dir": tmp_path, "request": "Add a feature"})
    monkeypatch.setattr(self_dev, "_git", lambda *args, **kwargs: "diff --git a/a.py")
    with patch.object(self_dev, "_agent_run", return_value="APPROVE") as agent_run:
        result = self_dev._review(tmp_path)

    assert result == "APPROVE"
    args = agent_run.call_args
    assert args.args[1] == self_dev.REVIEWER
    assert args.kwargs["tools"] == "Read,Grep,Glob"
    assert args.kwargs["allowed"] == "Read,Grep,Glob"
    assert args.kwargs["timeout"] == 900
    assert "Review this change to Ultron" in args.args[0]
