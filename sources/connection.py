"""Explicit connected commands only. Keep response bodies and URLs out of errors."""

import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from sources.youtube import Unavailable

SERVICE = "viral-coach"
BUNDLE = "private-connection-v1"
EMPTY = ("", "", "")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, headers=None, payload=None):
    try:
        data = None if payload is None else json.dumps(payload).encode()
        req = Request(url, data=data, headers=headers or {"Content-Type": "application/json"})
        try:
            response = build_opener(NoRedirect()).open(req, timeout=25)
        except HTTPError as error:
            response = error
        with response:
            obj = json.load(response)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    raise Unavailable("Connection failed")


def google(key):
    def call(resource, params):
        url = "https://youtube.googleapis.com/youtube/v3/" + resource + "?" + urlencode(params)
        obj = request(url, headers={"X-Goog-Api-Key": key})
        if isinstance(obj.get("items"), list):
            return obj["items"]
        error = obj.get("error", {})
        if (
            resource == "playlistItems"
            and error.get("code") == 404
            and any(item.get("reason") == "playlistNotFound" for item in error.get("errors", []))
        ):
            return None
        raise Unavailable("YouTube request refused")

    return call


def bot(token):
    def call(method, params):
        return request("https://api.telegram.org/bot" + token + "/" + method, payload=params)

    return call


def valid_keys(key, token):
    # Reject empty, truncated or URL-shaped inputs before constructing any requests.
    return (
        isinstance(key, str)
        and isinstance(token, str)
        and re.fullmatch(r"[A-Za-z0-9_-]{20,128}", key) is not None
        and re.fullmatch(r"[1-9][0-9]{0,15}:[A-Za-z0-9_-]{20,128}", token) is not None
    )


def valid_chat(chat):
    return (
        isinstance(chat, str)
        and re.fullmatch(r"[1-9][0-9]{0,15}", chat) is not None
        and int(chat) < (1 << 52)
    )


def verify_chat(call, chat):
    """Require the exact confirmed private destination. Never trust a name alone."""
    if not valid_chat(chat):
        return False
    try:
        reply = call("getChat", {"chat_id": chat})
        result = reply["result"]
        return (
            reply["ok"] is True
            and result["type"] == "private"
            and type(result["id"]) is int
            and str(result["id"]) == chat
        )
    except Exception:
        return False


def private_chat(call, ask=input):
    result = call("getUpdates", {"timeout": 0, "allowed_updates": ["message"]})
    if result.get("ok") is not True or not isinstance(result.get("result"), list):
        raise ValueError("Cannot read private Start")
    candidates = {}
    for item in result["result"]:
        message = item.get("message", {})
        chat = message.get("chat", {})
        if chat.get("type") != "private" or message.get("text", "").split()[:1] != ["/start"]:
            continue
        chat_id = chat.get("id")
        if type(chat_id) is not int or not valid_chat(str(chat_id)):
            raise ValueError("Invalid private chat")
        name = chat.get("username") or chat.get("first_name", "")
        candidates[chat_id] = "".join(c for c in name if c.isprintable())[:60].strip()
    if len(candidates) != 1:
        raise ValueError("Need one unambiguous private Start")
    chat_id, name = next(iter(candidates.items()))
    if (
        not name
        or ask(f"Use the private chat with {name}? Type yes to confirm. ").strip().lower() != "yes"
    ):
        raise ValueError("Chat not confirmed")
    return str(chat_id)


def windows_vault():
    from keyring.backends.Windows import WinVaultKeyring

    return WinVaultKeyring()


def credentials():
    """Read one complete connection, never stitch together old per-field entries."""
    try:
        vault = windows_vault()
        bundle = json.loads(vault.get_password(SERVICE, BUNDLE))
        if isinstance(bundle, list) and len(bundle) == 3:
            key, token, chat = bundle
            if valid_keys(key, token) and valid_chat(chat):
                return key, token, chat
    except ImportError:
        raise  # The interactive command can explain how to install keyring.
    except Exception:
        # A vault or decoding error must neither reveal raw data nor unlock a partial setup.
        pass
    return EMPTY
