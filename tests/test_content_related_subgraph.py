"""
Unit tests for app/core/graph/subgraphs/content_related_subgraph.py —
the dispatch between the implemented "enrolment_issues" and
"course_program_progress_issue" sub-categories (their own tools/prompt
modules) and every other, still-stubbed, content_related_issue sub-category
(stub_tools / STUB_SUBGRAPH_SYSTEM_PROMPT), plus the greeting-name
extraction this subgraph adds on top of BaseSubgraph (same pattern as
ProfileUserManagementSubgraph / RecognitionEngagementSubgraph).
"""

import json
import time
from unittest.mock import patch

import pytest

from app.core.graph.subgraphs.content_related_subgraph import (
    ContentRelatedSubgraph,
    _strip_quoted_reply,
    _user_authored_text,
)
from app.core.tools.certificate_tools import get_certificate_not_received_tools
from app.core.tools.content_resource_tools import get_content_resource_tools
from app.core.tools.course_progress_tools import get_course_progress_tools
from app.core.tools.enrolment_tools import get_enrolment_tools
from app.core.tools.event_tools import get_event_tools
from app.core.tools.stub_tools import get_stub_tools
from app.core.utils.config import settings
from app.core.utils.prompt_templates import (
    CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT,
    CERTIFICATE_NOT_RECEIVED_SYSTEM_PROMPT,
    CONTENT_RESOURCE_NOT_OPENING_SYSTEM_PROMPT,
    COURSE_PROGRESS_SYSTEM_PROMPT,
    ENROLMENT_ISSUES_SYSTEM_PROMPT,
    EVENT_ISSUES_SYSTEM_PROMPT,
    RATING_FEEDBACK_ISSUE_SYSTEM_PROMPT,
    STUB_SUBGRAPH_SYSTEM_PROMPT,
)


@pytest.fixture(autouse=True)
def _no_real_registration_lookup():
    """decide_node looks up emails/mobiles found in the ticket body. Never let a test hit
    the real iGOT API: default to "not registered"; tests that care patch it themselves."""
    with patch("app.core.graph.subgraphs.content_related_subgraph.find_registered_user", return_value=None):
        yield


def _tool_result(tool, summary_dict):
    return {"tool": tool, "summary": json.dumps(summary_dict)}


# ── _is_implemented ──────────────────────────────────────────────────────────

class TestIsImplemented:
    def test_enrolment_issues_is_implemented(self):
        subgraph = ContentRelatedSubgraph()

        assert subgraph._is_implemented({"sub_category": "enrolment_issues"}) is True

    def test_course_program_progress_issue_is_implemented(self):
        subgraph = ContentRelatedSubgraph()

        assert subgraph._is_implemented({"sub_category": "course_program_progress_issue"}) is True

    def test_rating_feedback_issue_is_implemented(self):
        subgraph = ContentRelatedSubgraph()

        assert subgraph._is_implemented({"sub_category": "unable_to_submit_rating_feedback"}) is True

    def test_certificate_issue_is_implemented(self):
        subgraph = ContentRelatedSubgraph()

        assert subgraph._is_implemented({"sub_category": "certificate_issue"}) is True

    def test_certificate_not_received_is_implemented(self):
        subgraph = ContentRelatedSubgraph()

        assert subgraph._is_implemented({"sub_category": "certificate_not_received"}) is True

    def test_content_resource_not_opening_is_implemented(self):
        subgraph = ContentRelatedSubgraph()

        assert subgraph._is_implemented({"sub_category": "content_resource_not_opening"}) is True

    def test_other_sub_categories_are_stubbed(self):
        subgraph = ContentRelatedSubgraph()

        for sub_category in [
            "nonexistent_sub_category",
            "",
        ]:
            assert subgraph._is_implemented({"sub_category": sub_category}) is False

    def test_missing_sub_category_is_stubbed(self):
        subgraph = ContentRelatedSubgraph()

        assert subgraph._is_implemented({}) is False


# ── system_prompt ─────────────────────────────────────────────────────────────

class TestSystemPrompt:
    def test_enrolment_issues_uses_dedicated_prompt(self):
        subgraph = ContentRelatedSubgraph()
        state = {"sub_category": "enrolment_issues", "main_category": "content_related_issue"}

        prompt = subgraph.system_prompt(state)

        assert prompt == ENROLMENT_ISSUES_SYSTEM_PROMPT.format(
            email="unknown", main_category="content_related_issue"
        )

    def test_course_program_progress_issue_uses_dedicated_prompt(self):
        subgraph = ContentRelatedSubgraph()
        state = {"sub_category": "course_program_progress_issue", "main_category": "content_related_issue"}

        prompt = subgraph.system_prompt(state)

        assert prompt == COURSE_PROGRESS_SYSTEM_PROMPT.format(
            email="unknown", main_category="content_related_issue"
        )

    def test_rating_feedback_issue_uses_dedicated_prompt(self):
        subgraph = ContentRelatedSubgraph()
        state = {"sub_category": "unable_to_submit_rating_feedback", "main_category": "content_related_issue"}

        prompt = subgraph.system_prompt(state)

        assert prompt == RATING_FEEDBACK_ISSUE_SYSTEM_PROMPT.format(
            email="unknown", main_category="content_related_issue"
        )

    def test_certificate_issue_uses_dedicated_prompt(self):
        subgraph = ContentRelatedSubgraph()
        state = {"sub_category": "certificate_issue", "main_category": "content_related_issue"}

        prompt = subgraph.system_prompt(state)

        assert prompt == CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT.format(
            email="unknown", main_category="content_related_issue"
        )

    def test_certificate_not_received_uses_dedicated_prompt(self):
        subgraph = ContentRelatedSubgraph()
        state = {"sub_category": "certificate_not_received", "main_category": "content_related_issue"}

        prompt = subgraph.system_prompt(state)

        assert prompt == CERTIFICATE_NOT_RECEIVED_SYSTEM_PROMPT.format(
            email="unknown", main_category="content_related_issue"
        )

    def test_certificate_not_received_prompt_covers_event_flow(self):
        prompt = CERTIFICATE_NOT_RECEIVED_SYSTEM_PROMPT
        for marker in ("EVENT FLOW", "STEP E1", "STEP E2", "E2-IN-PROGRESS", "E2-AVAILABLE", "E2-NOT-GENERATED"):
            assert marker in prompt
        assert "events are out of scope" not in prompt

    def test_certificate_not_received_prompt_tools_are_all_registered(self):
        subgraph = ContentRelatedSubgraph()
        registered = {t.name for t in subgraph.get_tools({"sub_category": "certificate_not_received"})}
        for tool_name in ("get_user_enrollments", "diagnose_certificate_receipt",
                          "get_user_events", "diagnose_event_certificate"):
            assert tool_name in CERTIFICATE_NOT_RECEIVED_SYSTEM_PROMPT
            assert tool_name in registered

    def test_content_resource_not_opening_uses_dedicated_prompt(self):
        subgraph = ContentRelatedSubgraph()
        state = {"sub_category": "content_resource_not_opening", "main_category": "content_related_issue"}

        prompt = subgraph.system_prompt(state)

        assert prompt == CONTENT_RESOURCE_NOT_OPENING_SYSTEM_PROMPT.format(
            email="unknown", main_category="content_related_issue"
        )

    def test_other_sub_category_uses_stub_prompt(self):
        subgraph = ContentRelatedSubgraph()
        state = {"sub_category": "nonexistent_sub_category", "main_category": "content_related_issue"}

        prompt = subgraph.system_prompt(state)

        assert prompt == STUB_SUBGRAPH_SYSTEM_PROMPT.format(
            email="unknown", main_category="content_related_issue"
        )

    def test_missing_state_fields_default(self):
        subgraph = ContentRelatedSubgraph()

        prompt = subgraph.system_prompt({"sub_category": "enrolment_issues"})

        assert prompt == ENROLMENT_ISSUES_SYSTEM_PROMPT.format(
            email="unknown", main_category="content_related_issue"
        )


# ── get_tools ─────────────────────────────────────────────────────────────────

class TestGetTools:
    def test_enrolment_issues_returns_enrolment_tools(self):
        subgraph = ContentRelatedSubgraph()

        tools = subgraph.get_tools({"sub_category": "enrolment_issues"})

        assert {t.name for t in tools} == {t.name for t in get_enrolment_tools()}

    def test_course_program_progress_issue_returns_course_progress_tools(self):
        subgraph = ContentRelatedSubgraph()

        tools = subgraph.get_tools({"sub_category": "course_program_progress_issue"})

        assert {t.name for t in tools} == {t.name for t in get_course_progress_tools()}

    def test_rating_feedback_issue_returns_no_tools(self):
        subgraph = ContentRelatedSubgraph()

        tools = subgraph.get_tools({"sub_category": "unable_to_submit_rating_feedback"})

        assert tools == []

    def test_certificate_issue_returns_get_user_details_only(self):
        subgraph = ContentRelatedSubgraph()

        tools = subgraph.get_tools({"sub_category": "certificate_issue"})

        assert [t.name for t in tools] == ["get_user_details"]

    def test_certificate_not_received_returns_certificate_not_received_tools(self):
        subgraph = ContentRelatedSubgraph()

        tools = subgraph.get_tools({"sub_category": "certificate_not_received"})

        assert {t.name for t in tools} == {t.name for t in get_certificate_not_received_tools()}

    def test_content_resource_not_opening_returns_content_resource_tools(self):
        subgraph = ContentRelatedSubgraph()

        tools = subgraph.get_tools({"sub_category": "content_resource_not_opening"})

        assert {t.name for t in tools} == {t.name for t in get_content_resource_tools()}

    def test_other_sub_category_returns_stub_tools(self):
        subgraph = ContentRelatedSubgraph()

        tools = subgraph.get_tools({"sub_category": "nonexistent_sub_category"})

        assert tools == get_stub_tools()

    def test_missing_sub_category_returns_stub_tools(self):
        subgraph = ContentRelatedSubgraph()

        tools = subgraph.get_tools({})

        assert tools == get_stub_tools()


# ── _extract_first_name / execute_node ──────────────────────────────────────

class TestExtractFirstName:
    def test_found_via_eligibility_profile(self):
        subgraph = ContentRelatedSubgraph()
        tool_results = [_tool_result("get_user_eligibility_profile", {"found": True, "first_name": "Meera"})]

        assert subgraph._extract_first_name(tool_results) == "Meera"

    def test_found_via_get_user_details_camel_case(self):
        subgraph = ContentRelatedSubgraph()
        tool_results = [_tool_result("get_user_details", {"firstName": "Bharath"})]

        assert subgraph._extract_first_name(tool_results) == "Bharath"

    def test_ignores_unrelated_tools(self):
        subgraph = ContentRelatedSubgraph()
        tool_results = [_tool_result("search_course_or_program", {"first_name": "Should Not Match"})]

        assert subgraph._extract_first_name(tool_results) is None

    def test_no_tool_results(self):
        subgraph = ContentRelatedSubgraph()

        assert subgraph._extract_first_name([]) is None

    def test_malformed_json_is_skipped_not_raised(self):
        subgraph = ContentRelatedSubgraph()
        tool_results = [{"tool": "get_user_eligibility_profile", "summary": "not valid json"}]

        assert subgraph._extract_first_name(tool_results) is None

    def test_found_false_with_no_first_name(self):
        subgraph = ContentRelatedSubgraph()
        tool_results = [_tool_result("get_user_eligibility_profile", {"found": False})]

        assert subgraph._extract_first_name(tool_results) is None

    def test_uses_last_matching_result(self):
        subgraph = ContentRelatedSubgraph()
        tool_results = [
            _tool_result("get_user_eligibility_profile", {"first_name": "First"}),
            _tool_result("get_user_eligibility_profile", {"first_name": "Second"}),
        ]

        assert subgraph._extract_first_name(tool_results) == "Second"


class TestExecuteNode:
    @patch("app.core.graph.subgraphs.base_subgraph.BaseSubgraph.execute_node")
    def test_merges_first_name_when_found(self, mock_super_execute):
        mock_super_execute.return_value = {
            "tool_results": [_tool_result("get_user_eligibility_profile", {"first_name": "Meera"})],
        }
        subgraph = ContentRelatedSubgraph()

        result = subgraph.execute_node({"ticket_id": "t1"})

        assert result["user_first_name"] == "Meera"

    @patch("app.core.graph.subgraphs.base_subgraph.BaseSubgraph.execute_node")
    def test_no_key_added_when_name_not_found(self, mock_super_execute):
        mock_super_execute.return_value = {"tool_results": []}
        subgraph = ContentRelatedSubgraph()

        result = subgraph.execute_node({"ticket_id": "t1"})

        assert "user_first_name" not in result


# ── event_related_issue ──────────────────────────────────────────────────────

class TestEventRelatedIssue:
    def test_is_implemented(self):
        assert ContentRelatedSubgraph()._is_implemented({"sub_category": "event_related_issue"}) is True

    def test_uses_dedicated_prompt(self):
        state = {"sub_category": "event_related_issue", "main_category": "content_related_issue"}

        prompt = ContentRelatedSubgraph().system_prompt(state)

        assert prompt == EVENT_ISSUES_SYSTEM_PROMPT.format(
            email="unknown", main_category="content_related_issue"
        )

    def test_uses_event_tools(self):
        tools = ContentRelatedSubgraph().get_tools({"sub_category": "event_related_issue"})

        assert tools == get_event_tools()


# ── CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT — combined-message regression guard ──
# Pure prompt-text check: the flow must always give re-download steps AND
# name-update steps together in one message, never split across a
# first-contact/follow-up pair. Guards against the old two-turn design
# silently coming back.

class TestCertificateNameIssuePromptCombinedMessage:
    def test_single_combined_step_present(self):
        assert "STEP 2 — Combined Response: Verify Name, Re-download, and Update If Needed" in CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT

    def test_no_separate_followup_step_present(self):
        assert "STEP 3" not in CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT

    def test_never_split_across_turns_instruction_present(self):
        assert "never split this across two separate turns" in CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT


# ── Unregistered sender → "share your registered email" draft ────────────────

class TestUnregisteredSenderDraft:
    """When a tool reports the sender's email has no iGOT account, enrollment could
    not be checked, so the reply must ask for the registered email — never claim
    'no enrollment found' — and must not call the decide LLM at all."""

    _NOT_REGISTERED = {"found": False, "status": "user_not_registered", "user_registered": False, "message": "x"}

    def _state(self, tool, email="nobody@example.com"):
        return {
            "ticket_id": "t1",
            "email": email,
            "sub_category": "certificate_not_received",
            "tool_results": [_tool_result(tool, self._NOT_REGISTERED)],
            "retry_count": 0,
            "graph_plan": [],
        }

    def _decide(self, state):
        sg = ContentRelatedSubgraph()
        with patch("app.core.graph.subgraphs.base_subgraph._llm") as llm, \
                patch.object(ContentRelatedSubgraph, "_item_name_missing", return_value=False):
            out = sg.decide_node(state)
            llm.invoke.assert_not_called()
        return out

    def test_draft_asks_for_registered_email(self):
        out = self._decide(self._state("get_user_enrollments"))

        assert out["needs_clarification"] is True
        assert out["is_resolved"] is True
        assert out["escalated_to_human"] is False
        draft = out["resolution_draft"]
        assert "Hi Sir/Ma" in draft
        assert "nobody@example.com" in draft
        assert "is not registered in our system" in draft
        assert "confirm the email address used to access and complete the course" in draft
        assert "Warm regards" in draft and "Karmayogi Bharat Team" in draft
        assert "could not locate any enrollment" not in draft

    def test_draft_is_not_wrapped_in_standard_template(self):
        from app.core.utils.constants import build_email_html

        draft = self._decide(self._state("diagnose_certificate_receipt"))["resolution_draft"]

        assert build_email_html(draft, name="Priya") == draft
        assert "Greetings from Karmayogi Bharat Support" not in draft

    def test_draft_keeps_aurora_marker(self):
        from app.core.utils.constants import AURORA_DRAFT_MARKER

        assert AURORA_DRAFT_MARKER in self._decide(self._state("get_user_events"))["resolution_draft"]

    def test_email_is_html_escaped(self):
        draft = self._decide(self._state("get_user_enrollments", email="<b>x</b>@y.com"))["resolution_draft"]

        assert "<b>x</b>" not in draft
        assert "&lt;b&gt;x&lt;/b&gt;@y.com" in draft

    def test_registered_user_still_uses_llm_decide(self):
        state = self._state("get_user_enrollments")
        state["tool_results"] = [_tool_result("get_user_enrollments", {"found": False, "message": "No enrollments found for this user."})]
        sg = ContentRelatedSubgraph()
        with patch("app.core.graph.subgraphs.base_subgraph._llm") as llm:
            llm.invoke.return_value.content = '{"resolved": true, "draft": "<p>ok</p>", "reason": "r"}'
            llm.invoke.return_value.usage_metadata = {}
            out = sg.decide_node(state)

        llm.invoke.assert_called_once()
        assert out["resolution_draft"] == "<p>ok</p>"


class TestUnregisteredSenderBodyEmail:
    """Sender has no iGOT account, but the user may name their registered email in the
    body. Check it: registered -> re-run the flow for it; otherwise ask for the registered
    email, naming the LAST address checked."""

    _NOT_REGISTERED = {"found": False, "status": "user_not_registered", "user_registered": False, "message": "x"}
    _FIND = "app.core.graph.subgraphs.content_related_subgraph.find_registered_user"

    def _state(self, message, **extra):
        return {
            "ticket_id": "t1",
            "email": "sender@x.com",
            "message": message,
            "sub_category": "certificate_not_received",
            "tool_results": [_tool_result("get_user_enrollments", self._NOT_REGISTERED)],
            "retry_count": 0,
            "graph_plan": [],
            **extra,
        }

    def _decide(self, state, lookup):
        with patch(self._FIND, side_effect=lookup) as find, \
                patch.object(ContentRelatedSubgraph, "_item_name_missing", return_value=False), \
                patch("app.core.graph.subgraphs.base_subgraph._llm") as llm:
            out = ContentRelatedSubgraph().decide_node(state)
            llm.invoke.assert_not_called()
        return out, find

    def test_registered_body_email_reruns_flow_for_it(self):
        out, find = self._decide(self._state("my registered email is real@x.com"), lambda e: {"id": "u1"})

        find.assert_called_once_with("real@x.com")
        assert out["is_resolved"] is False
        assert out["lookup_email"] == "real@x.com"
        assert out["tool_results"] == []
        assert out["checked_contacts"] == ["sender@x.com", "real@x.com"]
        assert out["email"] == "sender@x.com"          # reply still goes to the sender
        assert out["retry_count"] == 1
        assert not out.get("resolution_draft")

    def test_rerun_routes_back_to_plan_node(self):
        out, _ = self._decide(self._state("real@x.com"), lambda e: {"id": "u1"})

        assert ContentRelatedSubgraph().should_retry(out) == "plan_node"

    def test_unregistered_body_email_is_named_in_reply(self):
        out, find = self._decide(self._state("I used body@x.com for the course"), lambda e: None)

        find.assert_called_once_with("body@x.com")
        assert out["needs_clarification"] is True and out["is_resolved"] is True
        draft = out["resolution_draft"]
        assert "body@x.com" in draft
        assert "sender@x.com" not in draft
        assert "mentioned in your email" in draft
        assert "from which you contacted us" not in draft
        assert "is not registered in our system" in draft

    def test_last_checked_email_is_named_when_several_given(self):
        out, find = self._decide(self._state("tried first@x.com and second@x.com"), lambda e: None)

        assert [c.args[0] for c in find.call_args_list] == ["first@x.com", "second@x.com"]
        assert "second@x.com" in out["resolution_draft"]
        assert "first@x.com" not in out["resolution_draft"]
        assert out["checked_contacts"] == ["sender@x.com", "first@x.com", "second@x.com"]

    def test_stops_at_first_registered_body_email(self):
        out, find = self._decide(
            self._state("first@x.com second@x.com"),
            lambda e: {"id": "u1"} if e == "first@x.com" else None,
        )

        find.assert_called_once_with("first@x.com")
        assert out["lookup_email"] == "first@x.com"

    def test_no_body_email_keeps_sender_wording(self):
        out, find = self._decide(self._state("certificate not received for my course"), lambda e: None)

        find.assert_not_called()
        draft = out["resolution_draft"]
        assert "sender@x.com" in draft
        assert "from which you contacted us" in draft

    def test_sender_own_address_in_body_is_not_rechecked(self):
        out, find = self._decide(self._state("I am writing from Sender@x.com"), lambda e: None)

        find.assert_not_called()
        assert "sender@x.com" in out["resolution_draft"]

    def test_lookup_failure_escalates_instead_of_claiming_unregistered(self):
        def boom(_):
            raise RuntimeError("api down")

        out, _ = self._decide(self._state("real@x.com"), boom)

        assert out["escalated_to_human"] is True and out["is_resolved"] is True
        assert out["api_failure"] is True
        assert out["handoff_reason"]
        assert not out.get("resolution_draft")

    def test_rerun_pass_that_is_still_unregistered_names_the_lookup_email(self):
        state = self._state(
            "real@x.com",
            lookup_email="real@x.com",
            checked_contacts=["sender@x.com", "real@x.com"],
        )
        out, find = self._decide(state, lambda e: None)

        find.assert_not_called()                       # nothing new to check — no loop
        assert out["is_resolved"] is True
        assert "real@x.com" in out["resolution_draft"]

    def test_registered_sender_never_looks_at_body(self):
        state = self._state("real@x.com")
        state["tool_results"] = [_tool_result("get_user_enrollments", {"found": False, "message": "No enrollments found"})]
        with patch(self._FIND) as find, patch("app.core.graph.subgraphs.base_subgraph._llm") as llm:
            llm.invoke.return_value.content = '{"resolved": true, "draft": "<p>ok</p>", "reason": "r"}'
            llm.invoke.return_value.usage_metadata = {}
            ContentRelatedSubgraph().decide_node(state)

        find.assert_not_called()


class TestUnregisteredSenderBodyMobile:
    """Mobile numbers written in the body are checked after the body emails. Only what the
    user wrote counts — never the ticket payload's own phone field."""

    _NOT_REGISTERED = {"found": False, "status": "user_not_registered", "user_registered": False, "message": "x"}
    _FIND = "app.core.graph.subgraphs.content_related_subgraph.find_registered_user"

    def _state(self, message, **extra):
        return {
            "ticket_id": "t1", "email": "sender@x.com", "message": message,
            "sub_category": "certificate_not_received",
            "tool_results": [_tool_result("get_user_enrollments", self._NOT_REGISTERED)],
            "retry_count": 0, "graph_plan": [], **extra,
        }

    def _decide(self, state, lookup):
        with patch(self._FIND, side_effect=lookup) as find, \
                patch.object(ContentRelatedSubgraph, "_item_name_missing", return_value=False), \
                patch("app.core.graph.subgraphs.base_subgraph._llm"):
            out = ContentRelatedSubgraph().decide_node(state)
        return out, find

    @staticmethod
    def _user(email="acct@x.com"):
        return {"id": "u1", "profileDetails": {"personalDetails": {"primaryEmail": email}}}

    def test_registered_mobile_reruns_flow_with_the_accounts_email(self):
        out, find = self._decide(self._state("my number is 9876543210"), lambda c: self._user())

        find.assert_called_once_with("9876543210")
        assert out["is_resolved"] is False
        assert out["lookup_email"] == "acct@x.com"
        assert out["email"] == "sender@x.com"
        assert out["checked_contacts"] == ["sender@x.com", "9876543210"]

    def test_emails_are_checked_before_mobiles(self):
        out, find = self._decide(self._state("call 9876543210 or mail me@x.com"), lambda c: None)

        assert [c.args[0] for c in find.call_args_list] == ["me@x.com", "9876543210"]

    def test_registered_email_wins_and_mobile_is_not_checked(self):
        out, find = self._decide(
            self._state("9876543210 me@x.com"),
            lambda c: {"id": "u1"} if c == "me@x.com" else None,
        )

        find.assert_called_once_with("me@x.com")
        assert out["lookup_email"] == "me@x.com"

    def test_unregistered_mobile_is_named_in_reply(self):
        out, _ = self._decide(self._state("my number is +91 98765 43210"), lambda c: None)

        draft = out["resolution_draft"]
        assert "the mobile number 9876543210 mentioned in your email" in draft
        assert "sender@x.com" not in draft
        assert "email address" in draft          # still asks for the registered EMAIL

    def test_body_email_is_named_in_preference_to_a_mobile(self):
        out, _ = self._decide(self._state("me@x.com and 9876543210"), lambda c: None)

        draft = out["resolution_draft"]
        assert "the email address me@x.com mentioned in your email" in draft
        assert "9876543210" not in draft

    def test_registered_mobile_without_account_email_escalates(self):
        out, _ = self._decide(self._state("9876543210"), lambda c: {"id": "u1"})

        assert out["escalated_to_human"] is True and out["is_resolved"] is True
        assert out["api_failure"] is True
        assert "no email on record" in out["handoff_reason"]

    def test_payload_phone_field_is_not_checked(self):
        out, find = self._decide(self._state('{"phone": "9876543210", "body": "progress stuck"}'), lambda c: None)

        find.assert_not_called()
        assert "sender@x.com" in out["resolution_draft"]

    def test_mobile_lookup_failure_escalates(self):
        def boom(_):
            raise RuntimeError("api down")

        out, _ = self._decide(self._state("9876543210"), boom)

        assert out["escalated_to_human"] is True and out["api_failure"] is True


class TestUnregisteredSenderAlsoAsksItemName:
    """Unregistered sender AND no course/program/event named -> one reply asking for both."""

    _NOT_REGISTERED = {"found": False, "status": "user_not_registered", "user_registered": False, "message": "x"}
    _LLM = "app.core.graph.subgraphs.content_related_subgraph._llm"

    def _state(self, sub_category="course_program_progress_issue", message="course progress is not updating"):
        return {
            "ticket_id": "t1", "email": "sender@x.com", "message": message,
            "sub_category": sub_category,
            "tool_results": [_tool_result("get_user_course_enrollments", self._NOT_REGISTERED)],
            "retry_count": 0, "graph_plan": [],
        }

    def _decide(self, state, llm_reply):
        with patch(self._LLM) as llm:
            llm.model = "m"
            if isinstance(llm_reply, Exception):
                llm.invoke.side_effect = llm_reply
            else:
                llm.invoke.return_value.content = llm_reply
                llm.invoke.return_value.usage_metadata = {}
            out = ContentRelatedSubgraph().decide_node(state)
        return out, llm

    def test_asks_for_email_and_course_name_in_one_reply(self):
        out, _ = self._decide(self._state(), '{"name_mentioned": false}')

        draft = out["resolution_draft"]
        assert "sender@x.com" in draft and "is not registered in our system" in draft
        assert "<ul>" in draft
        assert "The email address registered on the platform" in draft
        assert "The exact name of the course or program as it appears on the platform" in draft
        assert out["needs_clarification"] is True and out["escalated_to_human"] is False

    def test_email_only_reply_when_course_name_given(self):
        out, _ = self._decide(self._state(message="progress stuck in Cyber Security Basics"), '{"name_mentioned": true}')

        draft = out["resolution_draft"]
        assert "confirm the email address used to access and complete the course" in draft
        assert "<ul>" not in draft

    def test_llm_failure_falls_back_to_email_only_reply(self):
        out, _ = self._decide(self._state(), RuntimeError("llm down"))

        assert "<ul>" not in out["resolution_draft"]
        assert out["is_resolved"] is True

    def test_unparseable_llm_reply_falls_back_to_email_only_reply(self):
        out, _ = self._decide(self._state(), "not json")

        assert "<ul>" not in out["resolution_draft"]

    def test_event_ticket_asks_for_event_name(self):
        out, _ = self._decide(self._state("event_related_issue", "event video not playing"), '{"name_mentioned": false}')

        assert "The exact name of the event as it appears on the platform" in out["resolution_draft"]

    def test_certificate_name_issue_never_asks_for_a_course(self):
        out, llm = self._decide(self._state("certificate_issue", "wrong name on certificate"), '{"name_mentioned": false}')

        llm.invoke.assert_not_called()
        assert "<ul>" not in out["resolution_draft"]

    def test_llm_sees_masked_message_only(self):
        _, llm = self._decide(self._state(message="mail me at real.person@x.com"), '{"name_mentioned": true}')

        sent = llm.invoke.call_args.args[0][1].content
        assert "real.person@x.com" not in sent

    def test_body_email_unregistered_also_asks_course_name(self):
        state = self._state(message="my email is body@x.com, progress not updating")
        with patch("app.core.graph.subgraphs.content_related_subgraph.find_registered_user", return_value=None), \
                patch(self._LLM) as llm:
            llm.model = "m"
            llm.invoke.return_value.content = '{"name_mentioned": false}'
            llm.invoke.return_value.usage_metadata = {}
            out = ContentRelatedSubgraph().decide_node(state)

        draft = out["resolution_draft"]
        assert "body@x.com" in draft and "mentioned in your email" in draft
        assert "The exact name of the course or program" in draft


class TestCertificateNameIssueUnregistered:
    """'Certificate name incorrect' (certificate_issue) uses get_user_details; an
    unregistered email must give the registered-email draft, not an escalation."""

    def test_real_get_user_details_result_triggers_registered_email_draft(self):
        from app.core.tools import certificate_tools

        resp = type("R", (), {"raise_for_status": lambda s: None,
                              "json": lambda s: {"result": {"response": {"content": []}}}})()
        with patch.object(certificate_tools.requests, "post", return_value=resp):
            summary = certificate_tools.get_user_details.func("nobody@example.com")

        state = {
            "ticket_id": "t1", "email": "nobody@example.com", "sub_category": "certificate_issue",
            "tool_results": [{"tool": "get_user_details", "summary": summary}],
            "retry_count": 0, "graph_plan": [],
        }
        with patch("app.core.graph.subgraphs.base_subgraph._llm") as llm:
            out = ContentRelatedSubgraph().decide_node(state)
            llm.invoke.assert_not_called()

        assert out["needs_clarification"] is True and out["escalated_to_human"] is False
        assert "is not registered in our system" in out["resolution_draft"]

    def test_fetch_user_info_still_reports_unregistered(self):
        from app.core.utils import helpers

        with patch.object(helpers, "get_user_details") as tool:
            tool.invoke.return_value = '{"error": "User details not found.", "status": "user_not_registered", "user_registered": false}'
            assert helpers.fetch_user_info("nobody@example.com") == (False, "")


# ── Contacts are taken only from what the USER wrote ─────────────────────────
# graph_router sends `json.dumps` of the Zoho ticket as the message: the user's incoming
# mails (role "user") and our own replies (role "agent"), newlines as backslash-n.

_SENDER = "sender@x.com"
_REAL = "real@x.com"
_QUOTED = "quoted-from-us@x.com"
_SUPPORT = settings.ZOHO_FROM_ADDRESS
_SUBJECT = "Fwd: certificate issue"
_COMPLAINT = "my certificate is missing"
_EARLIER_MAIL = f"old mail, write to {_QUOTED}"
_NOT_REGISTERED_RESULT = {"found": False, "status": "user_not_registered", "user_registered": False, "message": "x"}
_FIND_USER = "app.core.graph.subgraphs.content_related_subgraph.find_registered_user"

# Headers a mail client puts above the earlier mail it quotes (address wrapped onto its own lines).
_GMAIL_HEADER = f"On Mon, 21 Dec, 2026, 10:31 am Mission Karmayogi, <\n{_SUPPORT}\n> wrote:"
_ZOHO_HEADER = f'---- on Fri, 18 Dec 2026 10:16:25 +0530\n"KB IGOT"<\n{_SUPPORT}\n>\nwrote ----'
_OUTLOOK_HEADER = (
    f"From:\nMission Karmayogi <\n{_SUPPORT}\n>\nSent:\n23 December 2026 18:41\n"
    f"To:\nSender Name <\n{_SENDER}\n>\nSubject:\nRe:[## 488294 ##] course progress issue."
)


def _ticket_message(threads, **fields):
    return json.dumps({"email_threads": threads, **fields})


def _user(content):
    return {"role": "user", "author": "Sender (User)", "content": content}


def _agent(content):
    return {"role": "agent", "author": "Agent (Agent)", "content": content}


def _user_text(threads, **fields):
    return _user_authored_text(_ticket_message(threads, **fields))


# A forward whose addresses sit on their own lines, our earlier reply (with the "n" an old
# bug glued onto the support inbox), and a user reply that quotes our follow-up underneath.
_FORWARD = (
    f"---------- Forwarded message ---------\nFrom:\nSender Name\n<\n{_SENDER}\n>\n"
    f"Date: Thu, 17 Dec, 2026, 12:03 pm\nSubject: certificate issue\nTo:  <\n{_SUPPORT}\n>\n"
    "i learned the course at the portal\nbut certificate is not issued."
)
_AGENT_DRAFT = (
    f"Hi Sir/Ma'am,\nAs per our records, the email address\nn{_SUPPORT}\n"
    "mentioned in your email, is not registered in our system."
)
_USER_REPLY_QUOTING_US = f"{_COMPLAINT}\n{_GMAIL_HEADER}\n{_EARLIER_MAIL}"


class TestStripQuotedReply:
    @pytest.mark.parametrize("header", [
        pytest.param(_GMAIL_HEADER, id="gmail-address-wrapped"),
        pytest.param(_ZOHO_HEADER, id="zoho"),
        pytest.param("   on mon, 1 jan 2026 a@b.c WROTE:", id="indented-and-any-case"),
        pytest.param(f"\n\n{_GMAIL_HEADER}", id="blank-lines-before-header"),
        pytest.param(_OUTLOOK_HEADER, id="outlook-from-sent-to-subject"),
        pytest.param("from: a@b.c\nsent: Monday", id="outlook-any-case"),
        pytest.param("-----Original Message-----\nFrom: a@b.c", id="outlook-original-message"),
        pytest.param("---------- Forwarded message ---------\nFrom: <a@b.c>", id="gmail-forward"),
        pytest.param("   ---------- forwarded message ----------", id="forward-indented-and-any-case"),
        pytest.param("-------- Forwarded Message --------\nSubject: x", id="thunderbird-forward"),
    ])
    def test_cuts_the_quoted_mail_below_the_header(self, header):
        assert _strip_quoted_reply(f"{_COMPLAINT}\n{header}\n{_EARLIER_MAIL}") == _COMPLAINT

    def test_header_on_the_first_line_leaves_nothing(self):
        assert _strip_quoted_reply(f"{_GMAIL_HEADER}\n{_EARLIER_MAIL}") == ""

    @pytest.mark.parametrize("mail", [
        pytest.param("", id="empty"),
        pytest.param("no quote here", id="no-header"),
        pytest.param("I forwarded message a@b.c to you", id="forwarded-message-without-dashes"),
        pytest.param("I tried On Monday and support wrote: try again", id="On-not-at-line-start"),
        pytest.param("On " + "x" * 300 + " wrote:", id="header-longer-than-limit"),
        pytest.param("---- on Fri wrote", id="zoho-header-without-closing-dashes"),
        pytest.param("Mail from: HR\nsent: yesterday", id="From-not-at-line-start"),
        pytest.param("From: a@b.c\nDate: Monday\nSubject: x", id="from-without-sent"),
        pytest.param("From: " + "x" * 400 + "\nSent: Monday", id="from-header-longer-than-limit"),
    ])
    def test_leaves_other_text_alone(self, mail):
        assert _strip_quoted_reply(mail) == mail

    @pytest.mark.parametrize("filler", ["\n", " \n"])
    def test_long_run_of_blank_lines_is_not_slow(self, filler):
        mail = _COMPLAINT + filler * 40_000
        start = time.perf_counter()

        assert _strip_quoted_reply(mail) == mail
        assert time.perf_counter() - start < 2   # quadratic backtracking took ~15 s here


class TestUserAuthoredText:
    def test_keeps_user_mails_decoded(self):
        out = _user_text([_user("my id is\nreal@x.com\nthanks")])

        assert "\\" not in out
        assert out.splitlines() == ["my id is", "real@x.com", "thanks"]

    def test_joins_user_mails_and_skips_empty_ones(self):
        assert _user_text([_user("first"), _user(""), _user(None), _user("second")]) == "first\nsecond"

    def test_non_text_mail_content_is_read_as_text(self):
        assert _user_text([_user(12345)]) == "12345"

    def test_drops_agent_mails(self):
        out = _user_text([_user(_COMPLAINT), _agent("agent-mail@x.com")])

        assert out == _COMPLAINT

    @pytest.mark.parametrize("key", ["email", "Email", "phone", "mobile"])
    def test_drops_the_senders_own_contact_fields(self, key):
        out = _user_text([_user(_COMPLAINT)], **{key: "leaked-contact", "contact": {key: "nested-leak"}})

        assert out == _COMPLAINT

    def test_keeps_subject_and_description(self):
        out = _user_text([], subject=_SUBJECT, description="body from desc@x.com")

        assert out.splitlines() == [_SUBJECT, "body from desc@x.com"]

    def test_reads_nested_lists_and_dicts_and_ignores_numbers_and_nulls(self):
        out = _user_text(
            [], attachments=[["a@x.com"], [["deep@x.com"]]], count=3, ratio=1.5, flag=True, nothing=None,
            extra={"note": "n@x.com", "size": 7},
        )

        assert out.splitlines() == ["a@x.com", "deep@x.com", "n@x.com"]

    @pytest.mark.parametrize("threads", [
        pytest.param(None, id="null"),
        pytest.param([], id="empty"),
        pytest.param(["junk", 5, None], id="not-dicts"),
        pytest.param([{"content": "mail without a role"}], id="no-role"),
        pytest.param([{"role": "user", "content": None}], id="no-content"),
    ])
    def test_odd_email_threads_give_nothing(self, threads):
        assert _user_text(threads) == ""

    @pytest.mark.parametrize("msg", ["my email is a@x.com", '{"broken": ', "12345", '"just a string"', '["a@x.com"]'])
    def test_not_a_json_object_is_returned_unchanged(self, msg):
        assert _user_authored_text(msg) == msg

    @pytest.mark.parametrize("msg", [None, ""])
    def test_empty(self, msg):
        assert _user_authored_text(msg) == ""

    def test_cuts_the_quoted_earlier_mail(self):
        assert _user_text([_user(_USER_REPLY_QUOTING_US)]) == _COMPLAINT

    def test_cuts_the_quoted_earlier_mail_in_the_description_too(self):
        out = _user_text([], description=f"my id {_REAL}\n{_GMAIL_HEADER}\n{_EARLIER_MAIL}")

        assert out == f"my id {_REAL}"

    def test_cuts_a_forwarded_message_with_its_from_and_to_lines(self):
        out = _user_text([_user(f"{_COMPLAINT}\n{_FORWARD}")])

        assert out == _COMPLAINT

    def test_a_mail_that_is_only_a_forward_gives_nothing(self):
        assert _user_text([_user(_FORWARD)]) == ""

    def test_cuts_the_outlook_quoted_mail_with_its_from_and_to_lines(self):
        out = _user_text([_user(f"{_COMPLAINT}\n{_OUTLOOK_HEADER}\n{_EARLIER_MAIL}")])

        assert out == _COMPLAINT

    @pytest.mark.parametrize("stray", ["Ma\\’am", "a\\ b"])
    def test_a_stray_backslash_does_not_stop_the_ticket_being_decoded(self, stray):
        # Not valid JSON ("\’"): used to fall back to the raw dump, gluing "n" onto emails
        # and reading our own mails.
        msg = (
            '{"email_threads": [{"role": "user", "content": "hi ' + stray + '\\nreal@x.com"},'
            ' {"role": "agent", "content": "agent-mail@x.com"}]}'
        )

        out = _user_authored_text(msg)

        assert out.splitlines()[-1] == "real@x.com"
        assert "agent-mail@x.com" not in out

    def test_valid_escapes_are_kept_when_a_stray_backslash_is_repaired(self):
        msg = '{"email_threads": [{"role": "user", "content": "q \\"x\\" \\\\ \\u2019 Ma\\’am\\nreal@x.com"}]}'

        assert _user_authored_text(msg) == 'q "x" \\ \u2019 Ma’am\nreal@x.com'


class TestBodyContactsOnlyFromUserMails:
    def _first(self, message, lookup=lambda contact: None):
        checked = [_SENDER]
        with patch(_FIND_USER, side_effect=lookup) as find:
            found = ContentRelatedSubgraph._first_registered_body_contact({"message": message}, checked)
        return found, checked, find

    def _ticket_like_the_bug_report(self):
        return _ticket_message(
            [_user(_FORWARD), _agent(_AGENT_DRAFT), _user(_USER_REPLY_QUOTING_US)],
            email=_SENDER, subject=_SUBJECT,
        )

    def test_our_own_mails_and_the_forward_headers_give_nothing_to_check(self):
        found, checked, find = self._first(self._ticket_like_the_bug_report())

        assert found is None
        assert checked == [_SENDER]
        find.assert_not_called()

    def test_registered_email_the_user_wrote_is_looked_up_exactly_as_written(self):
        msg = _ticket_message([_user(f"I registered with\n{_REAL}\nplease check")], email=_SENDER)

        found, checked, find = self._first(msg, lookup=lambda contact: {"id": "u1"})

        find.assert_called_once_with(_REAL)
        assert found == (_REAL, {"id": "u1"})
        assert checked == [_SENDER, _REAL]

    @pytest.mark.parametrize("support_inbox", [_SUPPORT, "other-inbox@x.com", ""], ids=["default", "other", "unset"])
    @pytest.mark.parametrize("stray_backslash", [False, True], ids=["valid-json", "stray-backslash"])
    def test_outlook_quoted_from_and_to_are_never_looked_up(self, support_inbox, stray_backslash):
        # The quoted mail's From is our inbox: it must be ignored whatever ZOHO_FROM_ADDRESS is
        # set to (UAT may differ), and whether or not the ticket dump is valid JSON.
        msg = _ticket_message(
            [_user(_COMPLAINT), _agent(_AGENT_DRAFT),
             _user(f"Course name is X\n{_OUTLOOK_HEADER}\nHi Sir/Ma’am,\n{_EARLIER_MAIL}")],
            email=_SENDER,
        )
        if stray_backslash:
            msg = msg.replace("\\u2019", "\\’")

        with patch.object(settings, "ZOHO_FROM_ADDRESS", support_inbox):
            _, checked, find = self._first(msg)

        find.assert_not_called()
        assert checked == [_SENDER]

    def test_address_that_only_appears_in_our_mail_is_never_looked_up(self):
        msg = _ticket_message([_user(_COMPLAINT), _agent(f"write to agent-said@x.com\nn{_SUPPORT}")], email=_SENDER)

        _, checked, find = self._first(msg)

        find.assert_not_called()
        assert checked == [_SENDER]

    def test_only_the_mobile_the_user_wrote_is_looked_up(self):
        msg = _ticket_message(
            [_user("call me on 9876543210"), _agent("our team will call 9123456780")],
            email=_SENDER, phone="9000000001",
        )

        _, checked, find = self._first(msg)

        assert [call.args[0] for call in find.call_args_list] == ["9876543210"]
        assert checked == [_SENDER, "9876543210"]

    def test_plain_text_message_is_still_searched(self):
        found, _, find = self._first(f"my registered email is {_REAL}", lookup=lambda contact: {"id": "u1"})

        find.assert_called_once_with(_REAL)
        assert found == (_REAL, {"id": "u1"})

    def test_decide_asks_about_the_sender_not_a_garbled_support_address(self):
        state = {
            "ticket_id": "t1", "email": _SENDER, "sub_category": "certificate_not_received",
            "message": self._ticket_like_the_bug_report(),
            "tool_results": [_tool_result("get_user_enrollments", _NOT_REGISTERED_RESULT)],
            "retry_count": 0, "graph_plan": [],
        }
        with patch(_FIND_USER, return_value=None) as find, \
                patch.object(ContentRelatedSubgraph, "_item_name_missing", return_value=False):
            out = ContentRelatedSubgraph().decide_node(state)

        find.assert_not_called()
        assert out["checked_contacts"] == [_SENDER]
        draft = out["resolution_draft"]
        assert _SENDER in draft and "is not registered in our system" in draft
        assert "nmission" not in draft

    def test_the_item_name_check_still_sees_our_own_mails(self):
        """Only the contact search ignores our replies; the LLM nodes read the whole ticket."""
        state = {
            "ticket_id": "t1", "email": _SENDER, "sub_category": "course_program_progress_issue",
            "message": _ticket_message([_user("progress is stuck"), _agent("Please tell us the course name")]),
        }
        with patch("app.core.graph.subgraphs.content_related_subgraph._llm") as llm:
            llm.model = "m"
            llm.invoke.return_value.content = '{"name_mentioned": false}'
            llm.invoke.return_value.usage_metadata = {}
            assert ContentRelatedSubgraph()._item_name_missing(state) is True

        sent_to_llm = llm.invoke.call_args.args[0][1].content
        assert "progress is stuck" in sent_to_llm and "Please tell us the course name" in sent_to_llm
