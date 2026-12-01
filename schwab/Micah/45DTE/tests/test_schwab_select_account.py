"""The 45DTE account selector (schwab_select_account.py, 1 Dec 2026): lists the login's accounts, confirms by the last 4 digits, and
writes SCHWAB_ACCOUNT_LAST4 / SCHWAB_ACCOUNT_INDEX into the folder's .env in place. No network: the broker is a fake."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

import schwab_select_account as tool

NUMBERS = [{"accountNumber": "12345678", "hashValue": "HASH0"}, {"accountNumber": "87654321", "hashValue": "HASH1"}]
DETAILS = [
    {"securitiesAccount": {"accountNumber": "12345678", "type": "MARGIN",
                           "currentBalances": {"liquidationValue": 25000.5, "cashBalance": 12000.0, "buyingPower": 50000.0}}},
    {"securitiesAccount": {"accountNumber": "87654321", "type": "CASH",
                           "currentBalances": {"liquidationValue": 4100.0, "cashBalance": 4100.0, "availableFunds": 4100.0}}},
]
ENV_TEXT = ("# login B\r\nSCHWAB_APP_KEY=abc\r\nSCHWAB_APP_SECRET=def\r\n"
            "SCHWAB_ACCOUNT_INDEX=0   # counted from 0\r\nSCHWAB_ACCOUNT_LAST4=\r\n\r\nSCHWAB_MODE=live\r\nSCHWAB_LIVE_ORDERS=true\r\n")


def _resp(payload) -> httpx.Response:
    return httpx.Response(200, json=payload, request=httpx.Request("GET", "https://x"))


class FakeClient:
    def __init__(self, numbers=NUMBERS, details=DETAILS):
        self.numbers, self.details, self.calls = numbers, details, []

    def get_account_numbers(self):
        self.calls.append("get_account_numbers")
        return _resp(self.numbers)

    def get_accounts(self):
        self.calls.append("get_accounts")
        return _resp(self.details)


class FakeBroker:
    """Only what the selector touches: _get_client / _request / _json. Anything else would be an order path, which the selector must not have."""

    def __init__(self, client=None):
        self.client = client or FakeClient()

    def _get_client(self):
        return self.client

    def _request(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)

    @staticmethod
    def _json(resp):
        return resp.json()


def answers(*given):
    queue = list(given)
    asked: list[str] = []

    def ask(prompt: str = "") -> str:
        asked.append(prompt)
        return queue.pop(0)
    ask.asked = asked
    return ask


def printer():
    out: list[str] = []

    def p(*args, **kwargs):
        out.append(" ".join(str(a) for a in args))
    p.out = out
    return p


@pytest.fixture
def layout(tmp_path: Path) -> dict[str, Path]:
    """schwab/<Person>/<bot> folders like the repo: Ronnie/45DTE is the folder under test."""
    schwab = tmp_path / "trading" / "schwab"
    folders = {name: schwab / name for name in ("Ronnie/45DTE", "Micah/45DTE", "Micah/0dte", "Dawson/0dte")}
    for f in folders.values():
        f.mkdir(parents=True)
    (folders["Ronnie/45DTE"] / ".env").write_bytes(ENV_TEXT.encode("utf-8"))
    return folders


# ------------------------------------------------------------------ table

def test_merge_keeps_schwabs_order_and_shows_only_the_last_four_digits():
    rows = tool.merge_accounts(NUMBERS, DETAILS)
    assert [(r["index"], r["last4"], r["type"]) for r in rows] == [(1, "5678", "MARGIN"), (2, "4321", "CASH")]
    assert rows[0]["equity"] == 25000.5 and rows[1]["buying_power"] == 4100.0        # availableFunds when there is no buyingPower
    table = tool.format_table(rows, current_last4="4321")
    assert "...5678" in table and "...4321" in table and "$25,000.50" in table and "<- .env now" in table.splitlines()[2]
    assert "12345678" not in table and "87654321" not in table
    bare = tool.merge_accounts(NUMBERS, [])                                            # no balances: the accounts can still be chosen
    assert [(r["last4"], r["equity"]) for r in bare] == [("5678", None), ("4321", None)]


def test_choosing_needs_the_number_and_then_the_last_four_digits():
    rows = tool.merge_accounts(NUMBERS, DETAILS)
    ask = answers("2", "4321")
    assert tool.choose(rows, ask, lambda *a, **k: None)["last4"] == "4321"
    assert "4321" not in ask.asked[1] and "#2" in ask.asked[1]                       # read from the table, not retyped from the prompt
    for given in (("2", "9999"), ("2", ""), ("3",), ("0",), ("x",), ("",), ("-1",), ("²",), ("1" * 5000,), ("00002",)):
        assert tool.choose(rows, answers(*given), lambda *a, **k: None) is None, given
    assert tool.choose([], answers(), lambda *a, **k: None) is None


# ------------------------------------------------------------------ .env writing

def test_write_env_rewrites_the_two_lines_in_place_and_keeps_everything_else(tmp_path: Path):
    env = tmp_path / ".env"
    env.write_bytes(ENV_TEXT.encode("utf-8"))
    tool.write_env_account(env, "4321", 1)
    raw = env.read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")                   # CRLF kept
    text = raw.decode("utf-8")
    assert "SCHWAB_ACCOUNT_INDEX=1   # counted from 0\r\n" in text                     # the trailing comment survives
    assert "SCHWAB_ACCOUNT_LAST4=4321\r\n" in text
    assert text.startswith("# login B\r\nSCHWAB_APP_KEY=abc\r\n") and text.endswith("SCHWAB_LIVE_ORDERS=true\r\n")
    assert text.count("SCHWAB_ACCOUNT_LAST4=") == 1 and text.count("SCHWAB_ACCOUNT_INDEX=") == 1
    assert tool.read_env_account(env) == {"last4": "4321", "index": "1"}
    assert not env.with_name(".env.tmp").exists()


def test_write_env_appends_the_lines_when_the_file_has_none(tmp_path: Path):
    env = tmp_path / ".env"
    env.write_text("SCHWAB_APP_KEY=abc\nSCHWAB_MODE=sim\n", encoding="utf-8")
    tool.write_env_account(env, "5678", 0)
    assert env.read_text(encoding="utf-8") == "SCHWAB_APP_KEY=abc\nSCHWAB_MODE=sim\nSCHWAB_ACCOUNT_INDEX=0\nSCHWAB_ACCOUNT_LAST4=5678\n"
    env.write_text("SCHWAB_APP_KEY=abc", encoding="utf-8")                              # no final newline
    tool.write_env_account(env, "5678", 0)
    assert env.read_text(encoding="utf-8") == "SCHWAB_APP_KEY=abc\nSCHWAB_ACCOUNT_INDEX=0\nSCHWAB_ACCOUNT_LAST4=5678\n"


def test_write_env_refuses_when_there_is_no_env_file(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        tool.write_env_account(tmp_path / ".env", "5678", 0)
    assert tool.read_env_account(tmp_path / ".env") == {"last4": "", "index": ""}


# ------------------------------------------------------------------ the whole flow

def test_main_lists_chooses_confirms_and_writes_the_env(layout):
    here = layout["Ronnie/45DTE"]
    broker = FakeBroker()
    p = printer()
    assert tool.main([], lambda: broker, answers("2", "4321"), p, here=here) == 0
    assert tool.read_env_account(here / ".env") == {"last4": "4321", "index": "1"}
    text = (here / ".env").read_text(encoding="utf-8")
    assert "SCHWAB_APP_KEY=abc" in text and "SCHWAB_LIVE_ORDERS=true" in text and "SCHWAB_ACCOUNT_INDEX=1   # counted from 0" in text
    joined = "\n".join(p.out)
    assert "12345678" not in joined and "87654321" not in joined and "SCHWAB_ACCOUNT_LAST4=4321" in joined
    assert broker.client.calls == ["get_account_numbers", "get_accounts"]              # list only; nothing that could place an order


def test_main_changes_nothing_when_the_digits_do_not_match(layout):
    here = layout["Ronnie/45DTE"]
    before = (here / ".env").read_bytes()
    p = printer()
    assert tool.main([], lambda: FakeBroker(), answers("2", "1111"), p, here=here) == 1
    assert (here / ".env").read_bytes() == before
    assert any("Nothing was changed" in line for line in p.out)


def test_main_refuses_an_account_another_person_already_trades_unless_overridden(layout):
    here = layout["Ronnie/45DTE"]
    (layout["Dawson/0dte"] / "selected_account.json").write_text(json.dumps({"hash_value": "HASH1", "last4": "4321"}), encoding="utf-8")
    before = (here / ".env").read_bytes()
    p = printer()
    assert tool.main([], lambda: FakeBroker(), answers("2", "4321"), p, here=here) == 1
    assert (here / ".env").read_bytes() == before
    assert any("REFUSED" in line and "Dawson" in line and "0dte" in line for line in p.out)
    assert tool.main(["--allow-shared-account"], lambda: FakeBroker(), answers("2", "4321"), printer(), here=here) == 0
    assert tool.read_env_account(here / ".env")["last4"] == "4321"


def test_a_45dte_env_of_another_person_counts_too_but_the_same_persons_0dte_does_not(layout):
    here = layout["Ronnie/45DTE"]
    (layout["Micah/45DTE"] / ".env").write_text("SCHWAB_ACCOUNT_LAST4=5678\n", encoding="utf-8")
    assert [Path(*c.parts[-2:]) for c in tool.other_persons_using("5678", here)] == [Path("Micah/45DTE")]
    (layout["Micah/0dte"] / "selected_account.json").write_text(json.dumps({"hash_value": "HASH1", "last4": "4321"}), encoding="utf-8")
    assert tool.other_persons_using("4321", layout["Micah/45DTE"]) == []              # Micah's own 0DTE on Micah's account: the normal layout
    assert [Path(*c.parts[-2:]) for c in tool.other_persons_using("4321", here)] == [Path("Micah/0dte")]
    assert tool.other_persons_using("4321", layout["Ronnie/45DTE"].parents[2] / "45DTE") == []   # the paper folder has no person: no check


def test_show_and_list_change_nothing(layout):
    here = layout["Ronnie/45DTE"]
    tool.write_env_account(here / ".env", "4321", 1)
    before = (here / ".env").read_bytes()

    def no_broker():
        raise AssertionError("--show must not touch the network")
    p = printer()
    assert tool.main(["--show"], no_broker, answers(), p, here=here) == 0
    assert "...4321" in p.out[0] and "SCHWAB_ACCOUNT_INDEX=1" in p.out[0]
    p = printer()
    assert tool.main(["--list"], lambda: FakeBroker(), answers(), p, here=here) == 0
    joined = "\n".join(p.out)
    assert "...5678" in joined and "<- .env now" in joined and "Nothing was changed" in joined
    assert (here / ".env").read_bytes() == before


def test_main_explains_a_missing_env_and_a_failed_listing(tmp_path: Path):
    p = printer()
    assert tool.main([], lambda: FakeBroker(), answers(), p, here=tmp_path) == 1
    assert ".env.example" in p.out[0]
    (tmp_path / ".env").write_text("SCHWAB_APP_KEY=abc\n", encoding="utf-8")

    def broken():
        raise RuntimeError("token rejected")
    p = printer()
    assert tool.main([], broken, answers(), p, here=tmp_path) == 1
    assert "Could not list the Schwab accounts: token rejected" in p.out[0]
