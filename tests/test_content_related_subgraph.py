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
from unittest.mock import patch

from app.core.graph.subgraphs.content_related_subgraph import ContentRelatedSubgraph
from app.core.tools.certificate_tools import get_certificate_not_received_tools
from app.core.tools.content_resource_tools import get_content_resource_tools
from app.core.tools.course_progress_tools import get_course_progress_tools
from app.core.tools.enrolment_tools import get_enrolment_tools
from app.core.tools.event_tools import get_event_tools
from app.core.tools.stub_tools import get_stub_tools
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
        with patch("app.core.graph.subgraphs.base_subgraph._llm") as llm:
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
