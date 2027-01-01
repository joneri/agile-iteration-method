# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_byob_remote.py
"""BYOB transports. The caller owns authorization, preview and revision checks."""
from __future__ import annotations

from functools import wraps
import json
import os
import re
import subprocess
from http.client import HTTPException
from urllib import request
from urllib.parse import urlsplit


def _check(condition, reason="Unexpected backlog response. Refresh the source before retrying."):
    if not condition:
        raise ValueError(reason)


def _identifier(value, pattern):
    _check(isinstance(value, str) and re.fullmatch(pattern, value), "Invalid backlog target.")
    return value


def _target(provider, source, key=None):
    if provider == "github":
        _identifier(source, r"[a-zA-Z0-9-]+/(?!\.{1,2}$)[a-zA-Z0-9._-]+")
        if key is not None:
            _identifier(key, r"[1-9][0-9]*")
    elif provider == "trello":
        _identifier(source, r"[a-zA-Z0-9]{8}")
        if key is not None:
            _identifier(key, r"[a-f0-9]{24}")
    else:
        raise ValueError("Unsupported live backlog provider.")


def _github(path, method="GET", data=None, *, pages=False):
    _check(path.startswith("repos/"), "Invalid GitHub endpoint.")
    args = ["gh", "api", "--hostname", "github.com", "--method", method, path]
    if pages:
        args.extend(["--paginate", "--slurp"])
    if data is not None:
        args.extend(["--input", "-"])
    try:
        result = subprocess.run(args, input=json.dumps(data).encode() if data is not None else b"",
                                capture_output=True, check=True, timeout=60)
        response = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise ValueError("GitHub request failed. Check gh authentication and repository access. "
                         "Recheck remote state before retrying any write.") from None
    if pages:
        _check(isinstance(response, list) and response and all(isinstance(p, list) for p in response))
        return [row for page in response for row in page]
    return response


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _trello(path, method="GET", data=None):
    key, token = os.getenv("TRELLO_API_KEY"), os.getenv("TRELLO_TOKEN")
    _check(all(v and re.fullmatch(r"[a-zA-Z0-9._=-]+", v) for v in (key, token)),
           "Set TRELLO_API_KEY and TRELLO_TOKEN in the environment or use a connected adapter.")
    headers = {"Authorization": f'OAuth oauth_consumer_key="{key}", oauth_token="{token}"',
               "Content-Type": "application/json"}
    payload = json.dumps(data).encode() if data is not None else None
    req = request.Request("https://api.trello.com/1/" + path, data=payload, headers=headers, method=method)
    try:
        with request.build_opener(_NoRedirect()).open(req, timeout=30) as response:
            return json.load(response)
    except (OSError, HTTPException, ValueError):
        raise ValueError("Trello request failed. Check board access and credentials. "
                         "Recheck remote state before retrying any write.") from None


def _trello_pages(path):
    before = None
    while True:
        page = _trello(path + "&limit=1000" + (f"&before={before}" if before else ""))
        _check(isinstance(page, list))
        yield from page
        if len(page) < 1000:
            return
        ids = [_identifier(row["id"], r"[a-f0-9]{24}") for row in page]
        _check(ids == sorted(ids, reverse=True) and (not before or ids[-1] < before),
               "Cannot verify complete Trello history. No write sent.")
        before = ids[-1]


def _issue(source, row):
    _check("pull_request" not in row, "Pull requests are not backlog issues.")
    key = str(row["number"])
    _target("github", source, key)
    _check(row["html_url"].lower() == f"https://github.com/{source}/issues/{key}".lower(),
           "Issue outside the requested repository.")
    return dict(provider="github", source=source, key=key, uid=str(row["id"]), title=row["title"],
                body=row["body"] or "", state=row["state"], revision=row["updated_at"],
                url=row["html_url"], labels=[label["name"] for label in row["labels"]])


def _board(source):
    board = _trello(f"boards/{source}?fields=shortLink,closed&lists=open&list_fields=name")
    _check(board["shortLink"] == source and board["closed"] is False, "Wrong or archived board.")
    return board


def _card(board, row):
    key = row["id"]
    source = board["shortLink"]
    _target("trello", source, key)
    lists = {entry["id"]: entry["name"] for entry in board["lists"]}
    _check(row["idBoard"] == board["id"] and row["closed"] is False and row["idList"] in lists,
           "Card is archived or outside the active lists of this board.")
    url = urlsplit(row["url"])
    _check(url.scheme == "https" and url.netloc == "trello.com" and url.path.startswith("/c/"))
    return dict(provider="trello", source=source, key=key, uid=key, title=row["name"],
                body=row["desc"], revision=row["dateLastActivity"], state=row["idList"],
                url=row["url"], lists=lists)


def _rows(provider, source, status):
    if provider == "github":
        rows = _github(f"repos/{source}/issues?state={status}&per_page=100", pages=True)
        return (row for row in rows if "pull_request" not in row)
    fields = "idBoard,idList,name,desc,closed,dateLastActivity,url"
    return _trello_pages(f"boards/{source}/cards/{status}?fields={fields}")


def _validate_response(function):
    @wraps(function)
    def checked(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (KeyError, TypeError, AttributeError, IndexError):
            raise ValueError("Invalid input or remote response. Recheck remote state before retrying.") from None
    return checked


@_validate_response
def list_items(provider, source):
    """Fetch active items. Closed issues and archived cards are excluded."""
    _target(provider, source)
    rows = _rows(provider, source, "open")
    if provider == "github":
        return [_issue(source, row) for row in rows if row["state"] == "open"]
    board = _board(source)
    return [_card(board, row) for row in rows if not row["closed"]]


def _read(provider, source, key):
    """Read one item and check both its identity and its owning container."""
    _check(key is not None, "A backlog item key is required.")
    _target(provider, source, key)
    board = None
    if provider == "github":
        item = _issue(source, _github(f"repos/{source}/issues/{key}"))
    else:
        board = _board(source)
        item = _card(board, _trello(f"cards/{key}"))
    _check(item["key"] == key)
    return item, board


@_validate_response
def get_item(provider, source, key):
    return _read(provider, source, key)[0]


def _matches(action, bodies):
    body = action["body"].rstrip()
    marker = body.rpartition("\n")[2]
    _check(re.fullmatch(r"\[AIM:[0-9a-f]{64}\]", marker), "Missing AIM operation marker.")
    matches = [row for row, text in bodies if marker in (text or "")]
    _check(len(matches) <= 1, "Multiple matches for this AIM operation. Inspect them before retrying.")
    return matches


def _create(action, provider, source):
    github = provider == "github"
    title, body = action["title"], action["body"]
    board = None if github else _board(source)
    if board:
        _check(action.get("state") in [entry["id"] for entry in board["lists"]],
               "Choose an open list on the selected board.")
    field = "body" if github else "desc"
    matches = _matches(action, ((row, row[field]) for row in _rows(provider, source, "all")))
    if matches:
        item = _issue(source, matches[0]) if github else _card(board, matches[0])
    elif github:
        _check(_github(f"repos/{source}")["full_name"].lower() == source.lower(),
               "Requested repository moved. Check the target before creating an issue.")
        item = _issue(source, _github(f"repos/{source}/issues", "POST", dict(title=title, body=body)))
    else:
        item = _card(board, _trello("cards", "POST", dict(name=title, desc=body, idList=action["state"])))
    _check(item["title"] == title and _same_text(item["body"], body),
           "Created item differs. Inspect the remote item.")
    return item


def _same_text(actual, expected):
    return actual.replace("\r\n", "\n").rstrip() == expected.replace("\r\n", "\n").rstrip()


def _comment(action, path):
    github = action["provider"] == "github"
    if github:
        rows = _github(f"{path}/comments?per_page=100", pages=True)
        matches = _matches(action, ((row, row["body"]) for row in rows))
    else:
        rows = _trello_pages(f"{path}/actions?filter=commentCard")
        matches = _matches(action, ((row, row["data"]["text"]) for row in rows))
    if matches:
        response = matches[0]
    elif github:
        response = _github(f"{path}/comments", "POST", dict(body=action["body"]))
    else:
        response = _trello(f"{path}/actions/comments", "POST", dict(text=action["body"]))
    text = response["body"] if github else response["data"]["text"]
    _check(_same_text(text, action["body"]), "Comment differs. Inspect the remote discussion.")
    return {"commented": not matches}


@_validate_response
def apply_action(action, *, expected=None):
    """Carry out one authorized action. Reconcile create/comment retries by marker."""
    provider, source, op = action["provider"], action["source"], action["op"]
    _target(provider, source)
    if op == "create":
        return _create(action, provider, source)
    key = action["key"]
    item, board = _read(provider, source, key)
    _check(expected == {k: item[k] for k in ("uid", "revision", "state", "title", "body")},
           "Stale remote item. Refresh the preview before writing.")
    github = provider == "github"
    path = f"repos/{source}/issues/{key}" if github else f"cards/{key}"
    if op == "comment":
        return _comment(action, path)
    if op == "move" and not github:
        state = action["state"]
        _check(state in item["lists"], "Choose an open list on the selected board.")
        if item["state"] == state:
            return item
        result = _card(board, _trello(path, "PUT", dict(idList=state)))
    elif op == "close" and github:
        state = "closed"
        if item["state"] == state:
            return item
        result = _issue(source, _github(path, "PATCH", dict(state=state)))
    else:
        raise ValueError("Unsupported operation for this backlog provider.")
    _check(result["uid"] == item["uid"] and result["state"] == state)
    return result
