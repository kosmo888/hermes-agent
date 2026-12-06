"""The identity trailer names the connected client — and only when that client named itself.

A client label is self-declared attribution (``client.capabilities``), never a permission: the model
learns which interface renders its reply so it can pick output that interface can show. Clients that
send no label, and turns that have no client at all (CLI, messaging, cron), leave the trailer
byte-identical to what it was before.
"""

from types import SimpleNamespace

import pytest

from agent.system_prompt import _client_trailer_value, _timestamp_line


@pytest.fixture
def agent():
    return SimpleNamespace(
        model="test-model", provider="test-provider", platform="local",
        session_id=None, pass_session_id=False,
    )


def test_no_client_keeps_the_trailer_unchanged(monkeypatch, agent):
    monkeypatch.setattr("hermes_cli.plugin_session.turn_client", lambda: None)
    line = _timestamp_line(agent)
    assert "Client:" not in line
    assert "Platform: local" in line


def test_client_name_version_and_kind(monkeypatch, agent):
    monkeypatch.setattr(
        "hermes_cli.plugin_session.turn_client",
        lambda: {"name": "kyllene", "version": "0.22.0", "kind": "mobile"},
    )
    assert _timestamp_line(agent).endswith("Client: kyllene 0.22.0 (mobile)")


def test_client_name_only(monkeypatch, agent):
    monkeypatch.setattr("hermes_cli.plugin_session.turn_client", lambda: {"name": "kyllene"})
    assert _timestamp_line(agent).endswith("Client: kyllene")


def test_unknown_kind_and_blank_fields_are_dropped(monkeypatch, agent):
    monkeypatch.setattr(
        "hermes_cli.plugin_session.turn_client",
        lambda: {"name": "  kyllene  ", "version": "  ", "kind": None},
    )
    assert _timestamp_line(agent).endswith("Client: kyllene")


def test_a_label_without_a_name_is_not_a_client(monkeypatch, agent):
    monkeypatch.setattr("hermes_cli.plugin_session.turn_client", lambda: {"version": "0.22.0"})
    assert "Client:" not in _timestamp_line(agent)
    assert _client_trailer_value() == ""
