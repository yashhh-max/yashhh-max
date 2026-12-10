"""Byte the dev-cat: a shared ASCII pet that lives in README.md.

Usage:
  python pet.py act <feed|play|debug> <github-login>   # a visitor's move
  python pet.py tick                                    # time passes (cron)

Prints a short reply for the issue comment. Exits 2 on invalid input.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = Path(__file__).with_name("state.json")
README = ROOT / "README.md"
REPO = "yashhh-max/yashhh-max"

START, END = "<!-- PET:START -->", "<!-- PET:END -->"
ACTIONS = {"feed", "play", "debug"}
LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
COOLDOWN_S = 120
DECAY_PER_HOUR = {"food": 3.0, "joy": 2.5, "code": 1.5}

DEFAULT = {
    "born": "2026-12-10T00:00:00+00:00",
    "last_tick": None,
    "food": 80.0, "joy": 80.0, "code": 80.0,
    "xp": 0, "naps": 0,
    "players": {}, "last_seen": {}, "log": [],
}

ART = {
    "happy":  ["  /\\_/\\  ", " ( ^.^ ) ", " / >♥ <\\ "],
    "ok":     ["  /\\_/\\  ", " ( o.o ) ", " / >  <\\ "],
    "hungry": ["  /\\_/\\  ", " ( ;_; ) ", " / >o <\\ "],
    "bored":  ["  /\\_/\\  ", " ( -_- ) ", " / > z<\\ "],
    "buggy":  ["  /\\_/\\  ", " ( x_x ) ", " / ># <\\ "],
    "asleep": ["  /\\_/\\  ", " ( -.- ) ", " / >zZ<\\ "],
}
MOOD_TEXT = {
    "happy": "Byte is thriving. Peak developer energy.",
    "ok": "Byte is doing fine. Could use some attention.",
    "hungry": "Byte is starving. Pizza is a valid data type.",
    "bored": "Byte is bored. Someone throw a laser pointer.",
    "buggy": "Byte's code is full of bugs. Please debug!",
    "asleep": "Byte passed out from neglect. Any action wakes it up.",
}
REPLY = {
    "feed": "🍕 You fed Byte. Nom nom.",
    "play": "🧶 You played with Byte. Purr levels rising.",
    "debug": "🔧 You squashed a bug in Byte's code.",
}


def now() -> datetime:
    return datetime.now(timezone.utc)


def load() -> dict:
    if STATE.exists():
        return {**json.loads(json.dumps(DEFAULT)), **json.loads(STATE.read_text(encoding="utf-8"))}
    return json.loads(json.dumps(DEFAULT))


def save(s: dict) -> None:
    STATE.write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def clamp(v: float) -> float:
    return max(0.0, min(100.0, v))


def decay(s: dict, t: datetime) -> None:
    last = datetime.fromisoformat(s["last_tick"]) if s["last_tick"] else t
    hours = max(0.0, (t - last).total_seconds() / 3600)
    for k, rate in DECAY_PER_HOUR.items():
        s[k] = clamp(s[k] - rate * hours)
    s["last_tick"] = t.isoformat()


def mood(s: dict) -> str:
    stats = {"hungry": round(s["food"]), "bored": round(s["joy"]), "buggy": round(s["code"])}
    if max(stats.values()) <= 5:
        return "asleep"
    low = min(stats, key=stats.get)
    if stats[low] < 30:
        return low
    return "happy" if min(stats.values()) >= 70 else "ok"


def bar(v: float) -> str:
    n = round(v / 10)
    return "█" * n + "░" * (10 - n)


def link(action: str, label: str) -> str:
    url = (f"https://github.com/{REPO}/issues/new?title=pet%7C{action}"
           "&body=Just+press+%22Create%22.+Byte+updates+in+about+30+seconds.")
    return f'<a href="{url}"><kbd>{label}</kbd></a>'


def render(s: dict) -> str:
    m = mood(s)
    age_days = (now() - datetime.fromisoformat(s["born"])).days
    level = s["xp"] // 25 + 1
    art = ART[m]
    lines = [
        f"{art[0]}   Byte the dev-cat · lvl {level} · {age_days}d old",
        f"{art[1]}   food  {bar(s['food'])} {round(s['food']):>3}%",
        f"{art[2]}   joy   {bar(s['joy'])} {round(s['joy']):>3}%",
        f"            code  {bar(s['code'])} {round(s['code']):>3}%",
    ]
    top = sorted(s["players"].items(), key=lambda kv: -kv[1])[:5]
    board = " · ".join(f"@{u} ({n})" for u, n in top) or "nobody yet. Be the first!"
    recent = "<br>".join(f"<sub>{e}</sub>" for e in reversed(s["log"][-4:])) or "<sub>quiet so far…</sub>"
    return "\n".join([
        START, "<pre>", *lines, "</pre>", "",
        f"<p><b>{MOOD_TEXT[m]}</b></p>", "",
        f"<p>{link('feed', '🍕 feed')} &nbsp; {link('play', '🧶 play')} &nbsp; {link('debug', '🔧 debug')}</p>", "",
        f"<p><sub>🏆 Top caretakers: {board}</sub></p>", "",
        f"<p>{recent}</p>",
        END,
    ])


def write_readme(s: dict) -> None:
    text = README.read_text(encoding="utf-8")
    i, j = text.find(START), text.find(END)
    if i == -1 or j == -1:
        raise SystemExit("README is missing the PET markers")
    README.write_text(text[:i] + render(s) + text[j + len(END):], encoding="utf-8")


def act(action: str, user: str) -> str:
    if action not in ACTIONS or not LOGIN_RE.match(user):
        print("Invalid move.")
        sys.exit(2)
    t = now()
    s = load()
    decay(s, t)
    last = s["last_seen"].get(user)
    if last and (t - datetime.fromisoformat(last)).total_seconds() < COOLDOWN_S:
        save(s)
        write_readme(s)
        return "⏳ Byte needs a breather. Try again in a couple of minutes!"
    woke = mood(s) == "asleep"
    if action == "feed":
        s["food"] = clamp(s["food"] + 25)
    elif action == "play":
        s["joy"] = clamp(s["joy"] + 25)
        s["food"] = clamp(s["food"] - 5)
    else:
        s["code"] = clamp(s["code"] + 30)
        s["joy"] = clamp(s["joy"] - 5)
    if woke:
        s["naps"] += 1
    s["xp"] += 1
    s["players"][user] = s["players"].get(user, 0) + 1
    s["last_seen"][user] = t.isoformat()
    if len(s["last_seen"]) > 300:
        for k in sorted(s["last_seen"], key=s["last_seen"].get)[:100]:
            del s["last_seen"][k]
    verb = {"feed": "fed", "play": "played with", "debug": "debugged"}[action]
    s["log"] = (s["log"] + [f"@{user} {verb} Byte · {t:%b %d, %H:%M} UTC"])[-20:]
    save(s)
    write_readme(s)
    extra = " Byte woke up thanks to you!" if woke else ""
    return f"{REPLY[action]}{extra} Byte is now **{mood(s)}**. [Go see Byte](https://github.com/yashhh-max)"


def tick() -> str:
    s = load()
    decay(s, now())
    save(s)
    write_readme(s)
    return f"tick: {mood(s)}"


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "act":
        print(act(sys.argv[2], sys.argv[3]))
    elif len(sys.argv) == 2 and sys.argv[1] == "tick":
        print(tick())
    else:
        print(__doc__)
        sys.exit(2)
