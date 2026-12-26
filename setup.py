"""Interactive setup for the owner. Importing this module never accesses credentials."""

import json
import re
import sys
import tomllib
import warnings
from getpass import GetPassWarning, getpass
from uuid import uuid4
from zoneinfo import ZoneInfo

from run import ROOT, settings, settings_path, validate
from sources.connection import (
    BUNDLE,
    SERVICE,
    bot,
    private_chat,
    valid_keys,
    verify_chat,
    windows_vault,
)


def owner_consent():
    if not sys.stdin.isatty():
        return False
    print(
        "Owner setup for private testing only. Read PRIVACY.md in this folder first.\n"
        "Viral Coach uses YouTube API Services and stores public metadata on this PC.\n"
        "This setup contacts Telegram to identify your private chat. Enabling delivery later "
        "will send selected public details to that chat.\n"
        "By using connected features, you agree to be bound by the YouTube Terms of Service "
        "at https://www.youtube.com/t/terms\n"
        "Google Privacy Policy https://policies.google.com/privacy\n"
        "Only the account owner may agree. Press Enter to cancel."
    )
    answer = input("To agree to the privacy policy and YouTube terms, type I AGREE. ")
    return answer.strip() == "I AGREE"


def hidden(label):
    if not sys.stdin.isatty():
        raise ValueError("Use an interactive terminal")
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        value = getpass(label + ": ").strip()
    if not value:
        raise ValueError("Missing input")
    return value


def configure(vault):
    key = hidden("YouTube key")
    bot_value = hidden("Telegram bot token")
    if not valid_keys(key, bot_value):
        raise ValueError("Invalid key or bot token")
    call = bot(bot_value)
    chat = private_chat(call)
    if not verify_chat(call, chat):
        raise ValueError("Could not verify the chosen chat")
    # One vault write keeps a new bot from inheriting an old destination.
    vault.set_password(SERVICE, BUNDLE, json.dumps([key, bot_value, chat]))


def preferences():
    cfg, rules = settings()
    general = cfg["general"]
    zone = (
        input("Time zone, e.g. Asia/Tbilisi (Enter keeps current) ").strip() or general["timezone"]
    )
    ZoneInfo(zone)
    codes = (
        input("Language codes separated by spaces, e.g. en (Enter keeps current) ").lower().split()
    )
    codes = list(dict.fromkeys(codes or general["topics_languages"]))
    if not codes or not all(re.fullmatch("[a-z]{2}", c) for c in codes):
        raise ValueError("Invalid language codes")
    original = settings_path().read_bytes()
    text = original.decode("utf-8")
    for name, value in (("timezone", zone), ("topics_languages", codes)):
        text, count = re.subn(
            r"(?m)^" + name + r"[ \t]*=.*$", lambda _: name + " = " + json.dumps(value), text
        )
        if count != 1:
            raise ValueError("Unsupported settings layout")

    translations = cfg["finder"].get("translations", {})
    for code in codes:
        if code == "en" or code in translations:
            continue
        text += f"\n[finder.translations.{code}]\n"
        for topic in cfg["finder"]["topics"]:
            raw = input(f"Your {code} words for {topic}, separated by commas: ")
            values = [word.strip() for word in raw.split(",") if word.strip()]
            if not values:
                raise ValueError("Missing topic words")
            text += json.dumps(topic) + " = " + json.dumps(values, ensure_ascii=False) + "\n"
    validate(tomllib.loads(text), rules, connected=True)
    return original, text


def save_settings(original, text):
    local = ROOT / "data"
    local.mkdir(exist_ok=True)
    if settings_path().read_bytes() != original:
        raise ValueError("Settings changed during setup")
    for filename, content in (
        ("previous-settings.toml", original),
        ("settings.toml", text.encode()),
    ):
        tmp = local / f".{filename}.{uuid4().hex}.tmp"
        tmp.write_bytes(content)
        tmp.replace(local / filename)


def main():
    saved = False
    try:
        if not owner_consent():
            print("Setup cancelled. No connections made.")
            return 1
        vault = windows_vault()
        original, text = preferences()
        print("Press Start in the private bot chat before entering keys.")
        configure(vault)
        saved = True
        save_settings(original, text)
        print("Settings saved. Run python run.py check. Nothing sent.")
        return 0
    except ImportError:
        print("Setup needs keyring on Windows. See README.")
    except (Exception, KeyboardInterrupt):
        if saved:
            print(
                "The vault was updated but settings could not be saved. Check folder access and rerun setup."
            )
        else:
            print("Setup stopped. Check the time zone, topic lists, credentials and private Start.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
