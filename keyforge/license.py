"""KeyForge Pro licence activation via Polar's public customer-portal endpoints.

These endpoints need no access token, so nothing secret ships in the app:
the only credential sent is the customer's own licence key, plus the
public ``organization_id`` of the store (see ``config.POLAR_ORGANIZATION_ID``).
Docs: https://polar.sh/docs/features/benefits/validate-license-keys

Rules implemented here:
- No Pro from a key alone. A key only counts after Polar has activated
  this device (``activation_id`` stored) and validated it successfully.
- Revalidate when the last successful check is older than 24 h (the app
  does this in a background thread at startup, never blocking launch).
- Offline grace: Pro keeps working for 14 days after the last successful
  validation, so paying customers without a connection are not punished.
- A definitive answer from Polar (404/403: revoked, disabled, expired or
  activation removed) blocks Pro immediately, grace or not.
- There is no free trial/preview: Pro unlocks only with a paid licence
  activated and validated through Polar.

The 3-device limit itself is configured on the Polar benefit
("Limit Activations" = 3); the client only reports when it is reached.
"""
from __future__ import annotations

import json
import platform
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import __version__
from . import config as cfg

API_BASE = "https://api.polar.sh/v1/customer-portal/license-keys"
TIMEOUT_SECONDS = 8
REVALIDATE_AFTER_SECONDS = 24 * 3600
OFFLINE_GRACE_SECONDS = 14 * 86400
LICENSE_ACTIVATION_LIMIT = 3  # set on the Polar benefit; shown in the UI

NOT_CONFIGURED_MESSAGE = (
    "The store is not configured yet, so licence activation is "
    "unavailable in this build. The free version still works.")


@dataclass
class LicenseResult:
    status: str   # ok | not_configured | invalid | limit | offline |
                  # error | deactivated | no_license
    message: str

    @property
    def ok(self) -> bool:
        return self.status == "ok"


def _org(organization_id: str | None) -> str:
    return (cfg.POLAR_ORGANIZATION_ID if organization_id is None
            else organization_id).strip()


def device_label() -> str:
    """Human-readable device name for the activation list (no serials)."""
    name = platform.node().strip()
    system = platform.system().strip()
    label = f"{name} ({system})" if name and system else name or system
    return (label or "This device")[:80]


def _post(path: str, payload: dict, timeout: float = TIMEOUT_SECONDS):
    """POST JSON; return (status_code, body_dict). Raises OSError offline."""
    req = urllib.request.Request(
        API_BASE + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Accept": "application/json",
                 "User-Agent": f"KeyForge/{__version__}"},
        method="POST")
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


def _detail(body: dict) -> str:
    detail = body.get("detail") if isinstance(body, dict) else ""
    return detail if isinstance(detail, str) else ""


def activate(settings, key: str, label: str | None = None,
             organization_id: str | None = None, transport=None,
             now: float | None = None) -> LicenseResult:
    """Activate this device for ``key``. Mutates settings only on success."""
    org = _org(organization_id)
    if not org:
        return LicenseResult("not_configured", NOT_CONFIGURED_MESSAGE)
    key = (key or "").strip()
    if not key:
        return LicenseResult("invalid", "Paste your licence key first.")
    post = transport or _post
    try:
        code, body = post("/activate", {
            "key": key, "organization_id": org,
            "label": label or device_label()})
    except OSError:
        return LicenseResult(
            "offline",
            "No connection — activation needs internet once. "
            "Check your connection and try again.")
    if code in (200, 201) and body.get("id"):
        settings.license_key = key
        settings.license_activation_id = str(body["id"])
        settings.license_last_validated = time.time() if now is None else now
        settings.license_blocked = False
        return LicenseResult(
            "ok", "Licence activated on this device. Thank you ★")
    detail = _detail(body).lower()
    if code == 403 and "limit" in detail:
        return LicenseResult(
            "limit",
            f"This licence is already active on {LICENSE_ACTIVATION_LIMIT} "
            "devices. Deactivate one of them (or use the customer portal), "
            "then activate here.")
    if code in (403, 404):
        return LicenseResult(
            "invalid",
            "That licence key is not valid for this app — it may be "
            "revoked, disabled, expired, or mistyped.")
    return LicenseResult(
        "error", "The licence server returned an unexpected error. "
                 "Please try again in a few minutes.")


def validate(settings, organization_id: str | None = None, transport=None,
             now: float | None = None) -> LicenseResult:
    """Re-check the stored licence with Polar; updates the grace clock."""
    org = _org(organization_id)
    if not org:
        return LicenseResult("not_configured", NOT_CONFIGURED_MESSAGE)
    if not settings.license_key or not settings.license_activation_id:
        return LicenseResult("no_license",
                             "No licence is activated on this device.")
    post = transport or _post
    try:
        code, body = post("/validate", {
            "key": settings.license_key, "organization_id": org,
            "activation_id": settings.license_activation_id})
    except OSError:
        return LicenseResult(
            "offline",
            "No connection — Pro keeps working offline for up to "
            "14 days after the last successful check.")
    if code == 200 and body.get("status", "granted") == "granted":
        settings.license_last_validated = time.time() if now is None else now
        settings.license_blocked = False
        return LicenseResult("ok", "Licence verified ★")
    if code in (403, 404):
        # Revoked / disabled / expired / activation removed: definitive.
        settings.license_blocked = True
        return LicenseResult(
            "invalid",
            "This licence is no longer valid (revoked, disabled or "
            "expired), so Pro has been turned off on this device.")
    return LicenseResult(
        "error", "The licence server returned an unexpected error; "
                 "your offline grace period still applies.")


def deactivate(settings, organization_id: str | None = None,
               transport=None) -> LicenseResult:
    """Free this device's activation slot (e.g. before switching PC)."""
    org = _org(organization_id)
    if not org:
        return LicenseResult("not_configured", NOT_CONFIGURED_MESSAGE)
    if not settings.license_key or not settings.license_activation_id:
        return LicenseResult("no_license",
                             "No licence is activated on this device.")
    post = transport or _post
    try:
        code, _body = post("/deactivate", {
            "key": settings.license_key, "organization_id": org,
            "activation_id": settings.license_activation_id})
    except OSError:
        return LicenseResult(
            "offline",
            "No connection — this device could not be deactivated, "
            "so it still uses one of your device slots.")
    if code in (200, 204, 404):   # 404: already gone server-side
        settings.license_activation_id = ""
        settings.license_last_validated = 0.0
        settings.license_blocked = False
        return LicenseResult(
            "deactivated",
            "This device has been deactivated and its slot freed. "
            "You can activate your key on another device.")
    return LicenseResult(
        "error", "The licence server returned an unexpected error. "
                 "Please try again in a few minutes.")


def needs_revalidation(settings, now: float | None = None) -> bool:
    """True when a stored licence is due its (background) online check."""
    if not settings.license_key or not settings.license_activation_id:
        return False
    if settings.license_blocked:
        return True        # give a reinstated licence a chance each launch
    now = time.time() if now is None else now
    return now - settings.license_last_validated > REVALIDATE_AFTER_SECONDS
