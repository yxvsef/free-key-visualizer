"""Manual update check against GitHub Releases (About tab).

Deliberately boring and safe: the check runs only when the user clicks
"Check for updates", it only *reads* the public latest-release endpoint,
and it never downloads or installs anything. If a newer version exists
the app offers to open the release page in the browser and the user
downloads it themselves. Updates are free for everyone, Pro included:
the same licence key keeps working in the new version.

The transport is injectable so the whole decision (newer / up to date /
no public release yet / offline) is testable without any network.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import __version__

# The GitHub repository still carries the pre-rename name (v2.3.0 is not
# published yet); pointing here keeps the update check working until the
# repo itself is renamed to KeyForge.
REPO = "yxvsef/free-key-visualizer"
RELEASES_API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE_URL = f"https://github.com/{REPO}/releases"
TIMEOUT_SECONDS = 8


@dataclass
class UpdateResult:
    status: str   # update_available | up_to_date | no_release |
                  # offline | error
    message: str
    latest_version: str = ""
    release_url: str = ""

    @property
    def update_available(self) -> bool:
        return self.status == "update_available"


def parse_version(text: str) -> tuple | None:
    """Parse 'v2.3.1' / '2.3' / '2.3.1-beta.2' into a comparable tuple.

    Returns None for anything that is not a recognisable version, so a
    malformed tag can never be mistaken for an update. A pre-release
    sorts before the plain release of the same numbers.
    """
    match = re.fullmatch(
        r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-([0-9A-Za-z.-]+))?",
        (text or "").strip())
    if not match:
        return None
    major, minor, patch, pre = match.groups()
    numbers = (int(major), int(minor or 0), int(patch or 0))
    if pre is None:
        return numbers + (1, ())            # release > any pre-release
    parts = tuple((0, int(p)) if p.isdigit() else (1, p)
                  for p in pre.split("."))
    return numbers + (0, parts)


def is_newer(candidate: str, current: str) -> bool:
    """True only when both parse and candidate is strictly newer."""
    cand, cur = parse_version(candidate), parse_version(current)
    return cand is not None and cur is not None and cand > cur


def _get(url: str, timeout: float = TIMEOUT_SECONDS):
    """GET JSON; return (status_code, body_dict). Raises OSError offline."""
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": f"KeyForge/{__version__}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as exc:      # definitive HTTP answer
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except Exception:
            return exc.code, {}
    # URLError / timeout / DNS: no answer at all -> caller treats as offline.


def check_for_updates(current: str = __version__, transport=None) -> UpdateResult:
    """Ask GitHub for the latest release and compare with ``current``."""
    get = transport or _get
    try:
        code, body = get(RELEASES_API_URL)
    except OSError:
        return UpdateResult(
            "offline",
            "Could not check for updates — no connection. "
            "The app keeps working as it is; try again when you are online.")
    if code == 404:
        return UpdateResult(
            "no_release",
            "No public release has been published yet, so there is "
            f"nothing to update to. You are on v{current}.")
    if code != 200 or not isinstance(body, dict):
        return UpdateResult(
            "error",
            "GitHub did not answer as expected, so the update check "
            "could not be completed. Please try again later.")
    tag = str(body.get("tag_name") or "").strip()
    latest = tag[1:] if tag[:1] in ("v", "V") else tag
    if parse_version(latest) is None:
        return UpdateResult(
            "error",
            "The latest release has an unrecognised version tag, so "
            "the update check could not be completed.")
    release_url = str(body.get("html_url") or RELEASES_PAGE_URL)
    if is_newer(latest, current):
        return UpdateResult(
            "update_available",
            f"Version {latest} is available (you have v{current}). "
            "Updates are free — your Pro licence key, if you have one, "
            "keeps working in the new version.",
            latest_version=latest, release_url=release_url)
    return UpdateResult(
        "up_to_date",
        f"You are up to date — v{current} is the latest release.",
        latest_version=latest, release_url=release_url)
