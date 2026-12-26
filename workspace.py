"""Safe, offline operations shared by the desktop and the command line."""

import json
import re
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

import run


class SettingsError(ValueError):
    pass


@dataclass
class Trial:
    picks: list
    message: str
    receipt: dict
    saved: bool
    issue: str


def replace(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    staging.write_bytes(content)
    staging.replace(path)


def receipt_path():
    return run.ROOT / "data" / "last-demo.json"


def demo_settings(cfg):
    if run.BUNDLED:
        return tomllib.loads((run.ASSETS / "settings.toml").read_text(encoding="utf-8"))["finder"]
    return cfg["finder"]


def run_trial():
    picks, inbox, issue = [], [], ""
    try:
        cfg, rules = run.settings()
        run.validate(cfg, rules)
        finder = demo_settings(cfg)
        picks, inbox, notes = run.simulate(finder)
        if notes:
            issue = "The sample hit a read limit. Check the finder settings."
        elif len(inbox) != 1 or inbox[0].count("Sample only · no public link") != len(picks):
            issue = "The delivery check failed. Run the offline tests before continuing."
        elif len(picks) != len({p.channel.id for p in picks}) or len(picks) > finder["items"]:
            issue = "The selection check failed. Review the finder tests."
    except Exception:
        issue = "Could not run the sample. Check settings.toml and channels.toml."
    receipt = dict(
        checked_at=datetime.now(UTC).isoformat(timespec="seconds"),
        passed=not issue,
        starts=2 if inbox else 0,
        simulated_deliveries=len(inbox),
        picks=len(picks),
        sent=False,
    )
    saved = True
    try:
        replace(receipt_path(), json.dumps(receipt, indent=2).encode())
    except OSError:
        saved = False
    return Trial(picks, inbox[0] if inbox else "", receipt, saved, issue)


def last_demo():
    try:
        obj = json.loads(receipt_path().read_text(encoding="utf-8"))
        when = datetime.fromisoformat(obj["checked_at"])
        if when.tzinfo is None or type(obj["passed"]) is not bool or obj["sent"] is not False:
            return None
        counters = {key: obj[key] for key in ("starts", "simulated_deliveries", "picks")}
        if any(type(n) is not int or not 0 <= n <= 10 for n in counters.values()):
            return None
        if obj["passed"] and (
            obj["starts"] != 2 or obj["simulated_deliveries"] != 1 or obj["picks"] > 5
        ):
            return None
        return dict(
            checked_at=when.astimezone(UTC).isoformat(timespec="seconds"),
            passed=obj["passed"],
            sent=False,
            **counters,
        )
    except (OSError, ValueError, OverflowError, KeyError, TypeError):
        return None


def snapshot():
    from importlib.util import find_spec

    state = dict(
        schema=1,
        app="Viral Coach",
        last_demo=last_demo(),
        settings_valid=False,
        preferences_set=False,
        live_verified=False,
        readiness=[],
        coach_enabled=False,
        scoring_enabled=False,
        commands=[
            "python run.py status --json",
            "python run.py demo --json",
            "python -B -m unittest discover -s tests -v",
        ],
    )
    try:
        cfg, rules = run.settings()
        run.validate(cfg, rules)
        from finder import enabled, queries

        if not queries(cfg["finder"], ["en"]):
            raise ValueError("Missing search terms")
        state["settings_valid"] = True
        state["scoring_enabled"] = enabled(cfg["finder"], datetime.now(UTC))
        run.validate(cfg, rules, True)
        state["preferences_set"] = True
    except Exception:
        state["readiness"].append(
            "preferences_missing" if state["settings_valid"] else "invalid_settings"
        )
    for package in ("tzdata", "keyring"):
        if find_spec(package) is None:
            state["readiness"].append(package + "_missing")
    return state


def brief():
    return (
        "Viral Coach | Windows trial\n"
        "Read AI-INSTRUCTIONS.md first. Check the offline demo and explain the next step. "
        "Do not access credentials, connect accounts, install packages, schedule or send.\n\n"
        + json.dumps(snapshot(), indent=2)
    )


def offline(command, machine):
    trial = run_trial() if command == "demo" else None
    state = snapshot()
    if trial:
        state["last_demo"] = trial.receipt
        state["saved"] = trial.saved
    if machine:
        print(json.dumps(state, indent=2))
    elif trial:
        print("OFFLINE SAMPLE • Fictional channels, no links • Nothing sent\n")
        print(trial.message)
        print("\nDemo failed" if trial.issue else "\nDemo passed")
        if trial.issue:
            print(trial.issue)
        else:
            print("Two starts · 1 simulated delivery")
        if not trial.saved:
            print("Could not save this result. Extract the folder somewhere writable.")
    else:
        print(brief())
    return int(not state["settings_valid"] or bool(trial and (trial.issue or not trial.saved)))


EXTRA = {"preview_items": 5, "keyword_hits": 50, "uploads_per_channel": 20, "keywords": []}
BOUNDS = {
    "preview_items": (1, 20),
    "keyword_hits": (1, 50),
    "uploads_per_channel": (10, 50),
    "searches_per_day": (0, 30),
    "items": (1, 5),
    "look_back_days": (1, 28),
    "min_views": (0, 10**12),
    "min_subscribers": (0, 10**10),
    "max_subscribers": (0, 10**10),
}


def edit(original, values):
    """Edit only the requested Finder fields. Preserve all other TOML sections."""
    text = prepared(original, values)
    if run.settings_path().read_bytes() != original:
        raise SettingsError("Reopen this page to load changes from another editor.")
    if text.encode() != original:
        replace(run.ROOT / "data" / "before-desktop.toml", original)
        replace(run.ROOT / "data" / "settings.toml", text.encode())


def prepared(original, values):
    if run.settings_path().read_bytes() != original:
        raise SettingsError("Settings changed elsewhere. Reopen this page to reload them.")
    text = original.decode("utf-8")
    expected = tomllib.loads(text)
    finder = expected["finder"]
    for key, raw in values.items():
        raw = raw.strip()
        section, name = "finder", key
        if key == "send_at":
            if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", raw):
                raise SettingsError("Use a 24-hour time such as 08:00.")
            value = raw
        elif key == "keywords":
            value = keyword_list(raw)
            if value == examples(finder):
                value = []
        elif key in BOUNDS:
            low, high = BOUNDS[key]
            if not re.fullmatch("[0-9]{1,13}", raw) or not low <= int(raw) <= high:
                raise SettingsError(
                    f"{key.replace('_', ' ').title()} must be from {low} to {high}."
                )
            value = int(raw)
        elif key.startswith("topics.") and key[7:] in finder["topics"]:
            section, name = "finder.topics", key[7:]
            value = [s.strip() for s in raw.split(",") if s.strip()]
            if not value:
                raise SettingsError("Enter at least one search term for " + name + ".")
        else:
            raise SettingsError("Unsupported field.")
        dest = finder if section == "finder" else finder["topics"]
        if dest.get(name, EXTRA.get(name)) == value:
            continue
        dest[name] = value
        encoded = json.dumps(value, ensure_ascii=False)
        lines = text.splitlines(keepends=True)
        heading, count = "", 0
        for i, line in enumerate(lines):
            if line.strip().startswith("["):
                heading = line.split("#", 1)[0].strip()
            if heading == "[" + section + "]" and re.match(
                r"^\s*" + re.escape(name) + r"\s*=", line
            ):
                eol = line[len(line.rstrip("\r\n")) :]
                lines[i] = f"{name} = {encoded}" + eol
                count += 1
        if count == 0 and name in EXTRA and name not in tomllib.loads(text)["finder"]:
            place = next(
                (i + 1 for i, line in enumerate(lines) if line.strip() == "[finder]"), None
            )
            if place is not None:
                lines.insert(place, f"{name} = {encoded}\n")
                count = 1
        if count != 1:
            raise SettingsError("Custom settings layout detected. No changes made.")
        text = "".join(lines)
    if finder["min_subscribers"] > finder["max_subscribers"]:
        raise SettingsError("Maximum subscribers must be at least the minimum.")
    try:
        if tomllib.loads(text) != expected:
            raise ValueError()
        run.validate(expected, run.settings()[1])
    except Exception:
        raise SettingsError("Check your settings files. No changes made.") from None
    return text


def keyword_list(raw):
    seen = {}
    for term in raw.split(","):
        term = term.strip()
        if not term:
            continue
        if not term.isprintable() or len(term) > 100 or "|" in term or term.startswith("-"):
            raise SettingsError("Use plain keywords or phrases of up to 100 characters each.")
        seen.setdefault(term.casefold(), term)
    if not 1 <= len(seen) <= 100:
        raise SettingsError("Enter 1–100 search terms separated by commas.")
    return list(seen.values())


def examples(finder):
    return [term for terms in finder["topics"].values() for term in terms]


def filters(finder):
    return {
        **{k: str(finder.get(k, EXTRA.get(k))) for k in BOUNDS},
        "keywords": ", ".join(finder.get("keywords") or examples(finder)),
    }


def searches():
    path = run.ROOT / "data" / "searches.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_bytes())
        if not isinstance(data, dict):
            raise ValueError()
        for name, values in data.items():
            if not isinstance(values, dict) or not name or not name.isprintable() or len(name) > 40:
                raise ValueError()
            if not all(
                (k in BOUNDS or k == "keywords" or k.startswith("topics.")) and isinstance(v, str)
                for k, v in values.items()
            ):
                raise ValueError()
        return data
    except (ValueError, TypeError):
        raise SettingsError("Saved searches are unreadable. Check data/searches.json.") from None


def save_search(name, values):
    name = name.strip()
    if not name or len(name) > 40 or not name.isprintable():
        raise SettingsError("Give your search a name of 1 to 40 characters.")
    search = {k: v for k, v in values.items() if k != "send_at"}
    prepared(run.settings_path().read_bytes(), search)
    saved = searches()
    if name in saved:
        raise SettingsError("That name already exists. Choose a different name.")
    saved[name] = search
    replace(run.ROOT / "data" / "searches.json", json.dumps(saved, indent=2).encode())


def remove_search(name):
    saved = searches()
    saved.pop(name, None)
    replace(run.ROOT / "data" / "searches.json", json.dumps(saved, indent=2).encode())
