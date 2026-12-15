"""Tests for escalation-reason wording rules in prompt_templates."""
from app.core.utils.prompt_templates import BASE_DECIDE_HUMAN_MESSAGE


def test_escalation_reason_is_written_for_support_agents():
    assert "written for the human support agent" in BASE_DECIDE_HUMAN_MESSAGE


def test_escalation_reason_forbids_tool_and_api_names():
    assert "never mention tool, function or API names" in BASE_DECIDE_HUMAN_MESSAGE
    assert "verification tool" in BASE_DECIDE_HUMAN_MESSAGE  # named only as a forbidden term


def test_escalation_reason_asks_for_everyday_wording():
    assert "everyday words" in BASE_DECIDE_HUMAN_MESSAGE
    assert "which tool/API" not in BASE_DECIDE_HUMAN_MESSAGE


# ── Unregistered sender rule (KB-16592) ──────────────────────────────────────
import pytest

from app.core.utils.prompt_templates import (
    CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT,
    CERTIFICATE_NOT_RECEIVED_SYSTEM_PROMPT,
    CONTENT_RESOURCE_NOT_OPENING_SYSTEM_PROMPT,
    COURSE_PROGRESS_SYSTEM_PROMPT,
    EVENT_ISSUES_SYSTEM_PROMPT,
    _USER_NOT_REGISTERED_RULE,
)

_ENROLLMENT_LOOKUP_PROMPTS = [
    COURSE_PROGRESS_SYSTEM_PROMPT,
    CERTIFICATE_NOT_RECEIVED_SYSTEM_PROMPT,
    EVENT_ISSUES_SYSTEM_PROMPT,
    CONTENT_RESOURCE_NOT_OPENING_SYSTEM_PROMPT,
]


def test_unregistered_rule_forbids_no_enrollment_wording_and_ticket():
    assert "user_registered=false" in _USER_NOT_REGISTERED_RULE
    assert "NOT a\n  'no enrollment'" in _USER_NOT_REGISTERED_RULE
    assert "do NOT raise a ticket" in _USER_NOT_REGISTERED_RULE


def test_unregistered_rule_has_no_braces():
    # prompts are run through str.format(); a stray brace would break them
    assert "{" not in _USER_NOT_REGISTERED_RULE and "}" not in _USER_NOT_REGISTERED_RULE


@pytest.mark.parametrize("prompt", _ENROLLMENT_LOOKUP_PROMPTS)
def test_enrollment_lookup_prompts_include_unregistered_rule(prompt):
    assert _USER_NOT_REGISTERED_RULE in prompt


@pytest.mark.parametrize("prompt", _ENROLLMENT_LOOKUP_PROMPTS)
def test_enrollment_lookup_prompts_still_format(prompt):
    # the rule is concatenated into the prompt; str.format must still succeed
    assert "user_not_registered" in prompt.format(main_category="content_related_issue")


def test_certificate_name_prompt_does_not_escalate_unregistered_sender():
    assert "user_registered=false (status 'user_not_registered')" in CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT
    assert "Do NOT escalate and do NOT raise a ticket" in CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT
    assert "Sender email not registered (user_registered=false) -> NO ticket, no escalation" in CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT
