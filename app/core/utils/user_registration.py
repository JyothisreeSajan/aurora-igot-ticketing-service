"""
utils/user_registration.py
---------------------------
Shared "this email is not registered on iGOT" signal for the content_related_issue
tools that resolve email -> user record before checking enrollments.

Why this exists: an empty /user/v1/search result used to surface as a generic
"not found" / found=false, which the prompts treat the same as "no enrollment for
that course" — so an unregistered sender was told we could not locate their
enrollment, even though we never reached the enrollment check. A distinct marker
lets the subgraph short-circuit to a "please share your registered email" reply.
"""

import json

import requests

from app.core.utils.config import IGOT_API_HOST_URL, IGOT_KEY

USER_NOT_REGISTERED_STATUS = "user_not_registered"

_MESSAGE = (
    "The email address is not registered on the iGOT Karmayogi platform, so the "
    "user's enrollments could not be checked. This is NOT a 'no enrollment' result."
)


def user_not_registered_result(**extra) -> str:
    """JSON tool result for 'no user record exists for this email'.

    Carries `found` and `status` so every existing caller shape (list tools check
    `found`, diagnosis tools check `status`) sees a miss, and never an `error` key
    (that would be misread as an API failure).
    """
    return json.dumps({
        "found": False,
        "status": USER_NOT_REGISTERED_STATUS,
        "user_registered": False,
        "message": _MESSAGE,
        **extra,
    })


def is_user_not_registered(tool_summary: str) -> bool:
    """True when a tool result string is a user_not_registered_result()."""
    try:
        data = json.loads(tool_summary)
    except (TypeError, ValueError):
        return False
    return isinstance(data, dict) and data.get("user_registered") is False


def any_user_not_registered(tool_results: list) -> bool:
    """True when any accumulated tool result (state['tool_results']) reports an unregistered user."""
    return any(is_user_not_registered(r.get("summary", "")) for r in (tool_results or []))


def _search_user(filter_key: str, value: str) -> dict | None:
    resp = requests.post(
        f"{IGOT_API_HOST_URL}/api/private/user/v1/search",
        json={"request": {"filters": {filter_key: value}}},
        headers={"Authorization": f"Bearer {IGOT_KEY}", "Content-Type": "application/json"},
        timeout=10,
    )
    resp.raise_for_status()
    content = resp.json().get("result", {}).get("response", {}).get("content", [])
    return content[0] if content and content[0].get("id") else None


def find_registered_user_by_email(email: str) -> dict | None:
    """The iGOT user record for `email`, or None when no account exists.

    Raises on an API/network failure — callers must NOT treat that as "not registered",
    or a flaky API would tell users their (valid) email is unknown.
    """
    return _search_user("email", email)


def find_registered_user_by_mobile(mobile: str) -> dict | None:
    """Like find_registered_user_by_email, by mobile. The API filters on the plain
    10-digit "phone" (no country code), so only the last 10 digits are sent."""
    return _search_user("phone", "".join(ch for ch in mobile if ch.isdigit())[-10:])


def find_registered_user(contact: str) -> dict | None:
    """find_registered_user_by_email / _by_mobile, chosen by the shape of `contact`."""
    return find_registered_user_by_email(contact) if "@" in contact else find_registered_user_by_mobile(contact)


def account_email(user: dict) -> str:
    """The account's real email from a user-search record ("" when it has none)."""
    personal = (user.get("profileDetails") or {}).get("personalDetails") or {}
    return personal.get("primaryEmail") or user.get("email") or ""
