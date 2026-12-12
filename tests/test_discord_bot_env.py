import importlib
import os
import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("discord")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "deploy"))


def test_launchd_minimal_path_still_finds_docker_and_ngrok(monkeypatch):
    # launchd starts agents with PATH=/usr/bin:/bin:/usr/sbin:/sbin
    monkeypatch.setenv("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
    sys.modules.pop("discord_bot", None)
    importlib.import_module("discord_bot")
    for tool in ("docker", "ngrok"):
        assert shutil.which(tool), f"{tool} not on PATH: {os.environ['PATH']}"


def test_close_tunnels_without_ngrok_agent_is_not_an_error(monkeypatch):
    import discord_bot

    def refused(*args, **kwargs):
        raise discord_bot.URLError(ConnectionRefusedError(61, "Connection refused"))

    monkeypatch.setattr(discord_bot, "urlopen", refused)
    assert discord_bot.close_fusion_tunnels(8080) == 0


def test_log_result_redacts_api_key(caplog):
    import logging
    import subprocess

    import discord_bot

    done = subprocess.CompletedProcess([], 1, stdout="key=SECRET123 ok", stderr="")
    with caplog.at_level(logging.INFO, logger="fusion-bot"):
        discord_bot.log_result("deploy", done, "SECRET123")
    assert "SECRET123" not in caplog.text and "exit=1" in caplog.text
