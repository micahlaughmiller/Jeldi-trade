"""Choose the Schwab account this 45DTE bot trades (1 Dec 2026, Micah: "i need 45dte selector").

    python schwab_select_account.py            # list the accounts this folder's login can see, pick one, confirm with its last 4 digits
    python schwab_select_account.py --list     # only print the table (nothing changes)
    python schwab_select_account.py --show     # show the account .env names now (no network)

The 45DTE bot trades the account whose number ends in SCHWAB_ACCOUNT_LAST4 (config_45dte / this folder's .env); SCHWAB_ACCOUNT_INDEX is
only a cross-check. This script lists the linked accounts with the same token the bot uses, asks which one, makes you type its last 4 digits
from the table, and then writes BOTH lines into this folder's .env in place (every other line of the file is kept). A bot that is already
running keeps the account it started with: restart it after choosing.

One bot per account: an account that another PERSON'S folder already trades (its .env SCHWAB_ACCOUNT_LAST4, or a 0DTE selected_account.json)
is refused unless --allow-shared-account is given. The same person's 0DTE bot on the same account is the normal layout and is allowed.
Only the last four digits of an account number are ever shown or written. Needs a valid token: run schwab_login.py first if not.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
ENV_NAME = ".env"
KEY_LAST4 = "SCHWAB_ACCOUNT_LAST4"
KEY_INDEX = "SCHWAB_ACCOUNT_INDEX"


# ------------------------------------------------------------------ .env

def env_path(folder: Path) -> Path:
    return Path(folder) / ENV_NAME


def read_env_account(path: Path) -> dict[str, str]:
    """{"last4": ..., "index": ...} as the .env names them now ("" when a line is missing or the file is not there)."""
    try:
        from dotenv import dotenv_values
        values = dotenv_values(Path(path)) if Path(path).is_file() else {}
    except (OSError, ValueError):
        values = {}
    return {"last4": str(values.get(KEY_LAST4) or "").strip(), "index": str(values.get(KEY_INDEX) or "").strip()}


_LINE = re.compile(r"^(?P<lead>\s*(?:export\s+)?)(?P<key>[A-Za-z_][A-Za-z0-9_]*)\s*=(?P<rest>.*)$")
_TRAILING_COMMENT = re.compile(r"(?P<value>.*?)(?P<comment>\s+#.*)?$")


def _replace_value(line: str, value: str) -> str:
    """KEY=old  # note  ->  KEY=value  # note (a trailing comment is kept; the key spelling and any 'export' are kept)."""
    m = _LINE.match(line)
    assert m is not None
    rest = _TRAILING_COMMENT.match(m.group("rest"))
    comment = (rest.group("comment") if rest else None) or ""
    return f"{m.group('lead')}{m.group('key')}={value}{comment}"


def write_env_account(path: Path, last4: str, index: int) -> None:
    """Set SCHWAB_ACCOUNT_LAST4 and SCHWAB_ACCOUNT_INDEX in the .env, in place: existing lines are rewritten where they are (comments and
    every other line untouched, CRLF kept), missing lines are appended. Written atomically, so the bot never reads half a file."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"{path} does not exist: copy .env.example to .env in this folder (and fill in the app key) first")
    raw = path.read_bytes()
    newline = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8")
    lines = text.split("\n")
    trailing_newline = text.endswith("\n")
    if trailing_newline:
        lines = lines[:-1]
    wanted = {KEY_LAST4: str(last4), KEY_INDEX: str(int(index))}
    done: set[str] = set()
    out: list[str] = []
    for line in lines:
        bare = line.rstrip("\r")
        m = _LINE.match(bare)
        key = m.group("key") if m else None
        if key in wanted and key not in done:
            out.append(_replace_value(bare, wanted[key]))
            done.add(key)
        else:
            out.append(bare)
    for key in (KEY_INDEX, KEY_LAST4):
        if key not in done:
            out.append(f"{key}={wanted[key]}")
    body = newline.join(out) + newline
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(body.encode("utf-8"))
    os.replace(tmp, path)


# ------------------------------------------------------------------ the accounts

def _number(value: Any, default: float | None = None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _money(value: float | None) -> str:
    return "n/a" if value is None else f"${value:,.2f}"


def merge_accounts(numbers: list[dict], accounts: list[dict]) -> list[dict]:
    """One row per linked account, in Schwab's order (index = position in that list, counted from 1 for the table; the bot's
    SCHWAB_ACCOUNT_INDEX is that number MINUS 1): last 4 digits joined with the type and balances from get_accounts."""
    balances: dict[str, dict] = {}
    for item in accounts or []:
        acct = item.get("securitiesAccount", item) if isinstance(item, dict) else {}
        balances[str(acct.get("accountNumber", ""))] = acct
    rows = []
    for entry in numbers or []:
        number = str(entry.get("accountNumber", ""))
        acct = balances.get(number, {})
        bal = acct.get("currentBalances") or {}
        rows.append({
            "index": len(rows) + 1,
            "last4": number[-4:],
            "type": str(acct.get("type") or ""),
            "equity": _number(bal.get("liquidationValue"), _number(bal.get("equity"))),
            "cash": _number(bal.get("cashBalance")),
            "buying_power": _number(bal.get("buyingPower"), _number(bal.get("availableFunds"))),
        })
    return rows


def format_table(rows: list[dict], current_last4: str = "") -> str:
    lines = [f"  {'#':>2}  {'account':<10} {'type':<8} {'total value':>14} {'cash':>14} {'buying power':>14}"]
    for r in rows:
        mark = "   <- .env now" if current_last4 and r["last4"] == current_last4 else ""
        lines.append(f"  {r['index']:>2}  ...{r['last4']:<7} {r['type'] or '?':<8} {_money(r['equity']):>14} {_money(r['cash']):>14} "
                     f"{_money(r['buying_power']):>14}{mark}")
    return "\n".join(lines)


def choose(rows: list[dict], input_fn: Callable[[str], str] | None = None, print_fn: Callable[..., None] = print,
           current_last4: str = "") -> dict | None:
    """Show the accounts, ask which one, and make the user type its last four digits to confirm. None = nothing selected."""
    input_fn = input_fn or input                         # looked up when called (a default argument would bind the builtin early)
    if not rows:
        print_fn("No linked accounts were returned for this login.")
        return None
    print_fn("\nLinked Schwab accounts (this folder's login):")
    print_fn(format_table(rows, current_last4))
    answer = input_fn("\nWhich account should this 45DTE bot trade? Number (or Enter to skip): ").strip()
    if not answer:
        return None
    if not (answer.isascii() and answer.isdigit() and len(answer) <= 4) or not 1 <= int(answer) <= len(rows):
        print_fn(f"'{answer}' is not one of the numbers 1-{len(rows)}: nothing selected.")
        return None
    row = rows[int(answer) - 1]
    typed = input_fn(f"Type the last 4 digits of account #{row['index']} (read them from the table above) to confirm: ").strip()
    if typed != row["last4"]:
        print_fn("That does not match: nothing selected.")
        return None
    return row


# ------------------------------------------------------------------ one bot per account

def _person_folder(folder: Path) -> Path | None:
    """schwab/<Person>/<bot> -> schwab/<Person>; None for any other layout (the paper schwab/45DTE has no person)."""
    folder = Path(folder).resolve()
    if len(folder.parents) >= 2 and folder.parents[1].name.lower() == "schwab":
        return folder.parent
    return None


def other_persons_using(last4: str, here: Path) -> list[Path]:
    """Bot folders of OTHER persons (schwab/<Person>/<bot>) that already trade the account ending in last4: a 45DTE .env naming it in
    SCHWAB_ACCOUNT_LAST4, or a 0DTE selected_account.json. Two bots of two people on one account would each apply their own risk rules
    on the same money; the same person's 0DTE + 45DTE on one account is the normal layout and is not listed."""
    person = _person_folder(here)
    if person is None or not last4:
        return []
    found: list[Path] = []
    try:
        others = sorted(p for p in person.parent.iterdir() if p.is_dir() and p.resolve() != person.resolve())
    except OSError:
        return []
    for other_person in others:
        try:
            bots = sorted(p for p in other_person.iterdir() if p.is_dir())
        except OSError:
            continue
        for bot in bots:
            if read_env_account(env_path(bot))["last4"] == last4:
                found.append(bot)
                continue
            try:
                saved = json.loads((bot / "selected_account.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(saved, dict) and str(saved.get("last4") or "") == last4:
                found.append(bot)
    return found


# ------------------------------------------------------------------ main

def list_accounts(broker) -> tuple[list[dict], list[dict]]:
    client = broker._get_client()
    numbers = broker._json(broker._request(client.get_account_numbers))
    try:
        accounts = broker._json(broker._request(client.get_accounts))
    except Exception:                                    # noqa: BLE001 -- balances are a courtesy; the account numbers alone are enough to choose
        accounts = []
    return numbers, accounts


def main(argv: list[str] | None = None, broker_factory=None, input_fn=input, print_fn=print, here: Path = HERE) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--show", action="store_true", help="only show the account this folder's .env names now (no network)")
    parser.add_argument("--list", action="store_true", help="only print the linked accounts (nothing is changed)")
    parser.add_argument("--allow-shared-account", action="store_true",
                        help="allow an account that another person's folder already trades (two bots on one account: not recommended)")
    args = parser.parse_args(argv)
    env = env_path(here)
    current = read_env_account(env)
    if args.show:
        if current["last4"]:
            print_fn(f"{env} names account ...{current['last4']} ({KEY_INDEX}={current['index'] or '?'}). "
                     f"The bot's start-of-day report must show the same digits.")
        else:
            print_fn(f"{env} names no account yet ({KEY_LAST4} is blank): run  python schwab_select_account.py")
        return 0
    if not env.is_file():
        print_fn(f"{env} does not exist: copy .env.example to .env in this folder, fill in the app key and secret, log in "
                 f"(python schwab_login.py --force), then run this again.")
        return 1
    if broker_factory is None:
        import config_45dte
        from broker import SchwabBroker
        broker_factory = lambda: SchwabBroker(config_45dte, dry_run=True)   # noqa: E731 -- read-only use: it only lists accounts
    try:
        numbers, accounts = list_accounts(broker_factory())
    except Exception as exc:                             # noqa: BLE001 -- say what is wrong instead of a traceback
        print_fn(f"Could not list the Schwab accounts: {exc}")
        return 1
    rows = merge_accounts(numbers, accounts)
    if current["last4"]:
        print_fn(f"Currently in {ENV_NAME}: account ...{current['last4']} ({KEY_INDEX}={current['index'] or '?'})")
    if args.list:
        print_fn("\nLinked Schwab accounts (this folder's login):")
        print_fn(format_table(rows, current["last4"]) if rows else "  (none returned for this login)")
        print_fn(f"\nNothing was changed. Run  python schwab_select_account.py  to choose; the bot trades the account in {KEY_LAST4}.")
        return 0
    try:
        row = choose(rows, input_fn, print_fn, current["last4"])
    except (EOFError, KeyboardInterrupt):
        print_fn("\nCancelled: nothing was changed.")
        return 1
    if row is None:
        print_fn("\nNothing was changed: " + (f"{ENV_NAME} still names ...{current['last4']}." if current["last4"]
                                                else f"{KEY_LAST4} is still blank, so the bot refuses to start."))
        return 1
    clash = other_persons_using(row["last4"], here)
    if clash and not args.allow_shared_account:
        names = ", ".join(str(Path(*c.parts[-2:])) for c in clash)
        print_fn(f"\nREFUSED: account ...{row['last4']} is already the account of {names}. One bot per account: pick a different one "
                 f"here, or change the other folder's choice first. (schwab_select_account.py --allow-shared-account overrides this.)")
        print_fn("Nothing was changed.")
        return 1
    index = row["index"] - 1
    try:
        write_env_account(env, row["last4"], index)
    except OSError as exc:
        print_fn(f"Could not write {env}: {exc}. Nothing was changed.")
        return 1
    print_fn(f"\nSelected ...{row['last4']}: wrote {KEY_LAST4}={row['last4']} and {KEY_INDEX}={index} to {env}.")
    print_fn("This 45DTE bot will trade that account only. A bot that is already running keeps the account it started with: "
             "restart it, and check the start-of-day report shows the same digits.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
