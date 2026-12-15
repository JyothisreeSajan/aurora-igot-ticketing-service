"""
subgraphs/content_related_subgraph.py
-----------------------------------------
Specialist subgraph for Content Related Issues on iGOT Karmayogi.

Categories handled (from CATEGORY_SUBCATEGORY_MAP -> content_related_issue):
  - Enrolment Issues                        [implemented — SOP 1: unable to find/enroll
                                              in a course, program, moderated course, or
                                              event; SOP 2: request to unenroll/withdraw
                                              from an already-enrolled course, program, or
                                              event; see ENROLMENT_ISSUES_SYSTEM_PROMPT]
  - Course / Program Progress Issue         [implemented — progress not updating,
                                              for courses/programs (events out of
                                              scope); certificate-not-generated is
                                              NOT handled here — see Certificate Not
                                              Received below; see
                                              COURSE_PROGRESS_SYSTEM_PROMPT]
  - Content / Resource Not Opening          [implemented — mobile-app case: suggests
                                              switching to desktop/laptop or enabling
                                              desktop mode in the mobile browser, then
                                              asks for device/app details if it still
                                              fails; web-browser case (UC-04): matches
                                              course/resource from the ticket text,
                                              diagnoses by resource type — guides YouTube
                                              playback issues (network-restriction check +
                                              mobile-app workaround), escalates everything
                                              else (SCORM/PDF/MP4/assessment/other); see
                                              CONTENT_RESOURCE_NOT_OPENING_SYSTEM_PROMPT]
  - Event Related Issue                     [implemented — event video missing / not
                                              playing / progress not updating (event
                                              certificate: see Certificate Not Received); see
                                              EVENT_ISSUES_SYSTEM_PROMPT]
  - Certificate Issue                       [implemented — Incorrect Name on Certificate:
                                              fetches the profile's on-file name, guides a
                                              re-download, and if still wrong, guides a
                                              profile-name update + re-download; see
                                              CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT]
  - Certificate Not Received / Generated    [implemented — UC-03, courses, programs and
                                              events: certificate not received/generated; guides
                                              download once available (issued, or completed
                                              >24h ago), or asks the user to wait if within
                                              24h of completion; see
                                              CERTIFICATE_NOT_RECEIVED_SYSTEM_PROMPT]
  - Unable to submit rating/feedback        [implemented — no tool call; explains progress-
                                              update delay and that rating isn't required for
                                              certificate generation; see
                                              RATING_FEEDBACK_ISSUE_SYSTEM_PROMPT]

Stub sub-categories still create a support ticket and route to a human
specialist via STUB_SUBGRAPH_SYSTEM_PROMPT, same as before.
"""

import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from app.core.graph.state import TicketState
from app.core.graph.subgraphs.base_subgraph import BaseSubgraph, _extract_body_emails, _llm, _plan_step
from app.core.tools.certificate_tools import get_certificate_not_received_tools, get_user_details
from app.core.tools.content_resource_tools import get_content_resource_tools
from app.core.tools.course_progress_tools import get_course_progress_tools
from app.core.tools.enrolment_tools import get_enrolment_tools
from app.core.tools.event_tools import get_event_tools
from app.core.tools.stub_tools import get_stub_tools
from app.core.utils.constants import build_unregistered_content_email
from app.core.utils.helpers import mask_pii_default
from app.core.utils.token_tracker import token_tracker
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
from app.core.utils.user_registration import any_user_not_registered, find_registered_user_by_email

logger = logging.getLogger(__name__)

# Each implemented sub-category maps to its own (prompt, tools-getter) pair.
# Any sub-category not listed here falls through to the generic stub.
_SUB_CATEGORY_PROMPTS: dict[str, str] = {
    "enrolment_issues": ENROLMENT_ISSUES_SYSTEM_PROMPT,
    "course_program_progress_issue": COURSE_PROGRESS_SYSTEM_PROMPT,
    "event_related_issue": EVENT_ISSUES_SYSTEM_PROMPT,
    "content_resource_not_opening": CONTENT_RESOURCE_NOT_OPENING_SYSTEM_PROMPT,
    "unable_to_submit_rating_feedback": RATING_FEEDBACK_ISSUE_SYSTEM_PROMPT,
    "certificate_issue": CERTIFICATE_NAME_ISSUE_SYSTEM_PROMPT,
    "certificate_not_received": CERTIFICATE_NOT_RECEIVED_SYSTEM_PROMPT,
}
_SUB_CATEGORY_TOOLS = {
    "enrolment_issues": get_enrolment_tools,
    "course_program_progress_issue": get_course_progress_tools,
    "event_related_issue": get_event_tools,
    "content_resource_not_opening": get_content_resource_tools,
    "unable_to_submit_rating_feedback": lambda: [],  # no tool call needed for this SOP
    "certificate_issue": lambda: [get_user_details],
    "certificate_not_received": get_certificate_not_received_tools,
}

# Sub-categories whose flow needs the user to name a course/program/event, mapped to the
# noun used when asking for it. Others (e.g. certificate_issue — name on the certificate)
# never need one, so the unregistered reply must not ask.
_ITEM_NOUN = {
    "course_program_progress_issue": "course or program",
    "certificate_not_received": "course, program or event",
    "event_related_issue": "event",
    "content_resource_not_opening": "course or program",
    "enrolment_issues": "course, program or event",
}

_ITEM_NAME_CHECK_SYSTEM = (
    "You read a learner's support ticket for an online learning platform. Decide whether it "
    "names a SPECIFIC course, program or event — an actual title (e.g. 'Cyber Security Basics'). "
    "Generic words alone ('my course', 'the program', 'a certificate') do NOT count. "
    "Reply with only JSON: {\"name_mentioned\": true} or {\"name_mentioned\": false}."
)


class ContentRelatedSubgraph(BaseSubgraph):

    CATEGORY = "content_related_issue"

    def _is_implemented(self, state: TicketState) -> bool:
        return state.get("sub_category") in _SUB_CATEGORY_PROMPTS

    def system_prompt(self, state: TicketState) -> str:
        sub_category = state.get("sub_category")
        prompt = _SUB_CATEGORY_PROMPTS.get(sub_category, STUB_SUBGRAPH_SYSTEM_PROMPT)
        return prompt.format(
            email=state.get("email", "unknown"),
            main_category=state.get("main_category", "content_related_issue"),
        )

    def get_tools(self, state: TicketState) -> list:
        tools_fn = _SUB_CATEGORY_TOOLS.get(state.get("sub_category"))
        if tools_fn is None:
            return get_stub_tools()
        return tools_fn()

    # ── Unregistered sender ──────────────────────────────────────────────────
    # The enrollment tools resolve email -> user first. If that finds no account,
    # enrollment could not be checked at all, so "no enrollment found" would be a
    # false statement. Users often write the email they registered with in the body,
    # so before asking for it we look for one there:
    #   * a body email that IS registered -> re-run the flow for that account
    #     (tools get it via state["lookup_email"]; the reply still goes to the sender)
    #   * none registered / none given    -> ask for the registered email, naming the
    #     LAST address checked.
    # Handled in code (not left to the LLM): the LLM only sees a PII-masked message, so
    # it cannot read the body email, and the wording must be the fixed template.

    def _item_name_missing(self, state: TicketState) -> bool:
        """True when this ticket needs a course/program/event name and does not give one.

        One small LLM call (masked text), made only when the sender is unregistered.
        Any failure answers False: we then send the email-only reply, as before, rather
        than risk asking for a name the user already gave.
        """
        if state.get("sub_category") not in _ITEM_NOUN:
            return False
        try:
            resp = _llm.invoke([
                SystemMessage(content=_ITEM_NAME_CHECK_SYSTEM),
                HumanMessage(content=mask_pii_default(state.get("message", ""))),
            ])
            usage = getattr(resp, "usage_metadata", None) or {}
            token_tracker.record(
                ticket_id=state.get("ticket_id", ""),
                email=state.get("email", ""),
                model=_llm.model,
                prompt_tokens=usage.get("input_tokens", 0),
                completion_tokens=usage.get("output_tokens", 0),
                total_tokens=usage.get("total_tokens", 0),
                node="item_name_check",
                category=self.CATEGORY,
            )
            raw = resp.content.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
            return json.loads(raw).get("name_mentioned") is False
        except Exception as e:
            logger.warning(f"[{self.CATEGORY}] item-name check failed, not asking for it: {e}")
            return False

    def decide_node(self, state: TicketState) -> TicketState:
        if not any_user_not_registered(state.get("tool_results")):
            return super().decide_node(state)

        checked = self._emails_already_checked(state)
        try:
            registered = self._first_registered_body_email(state, checked)
        except Exception as e:
            # Can't tell registered from unregistered — never claim "not registered".
            logger.error(f"[{self.CATEGORY}] body-email lookup failed: {e}. ticket={state.get('ticket_id', 'unknown')}")
            return self._escalate_lookup_failure(state, checked)

        if registered:
            logger.info(f"[{self.CATEGORY}] decide: body email is registered on iGOT — re-running flow for it. ticket={state.get('ticket_id', 'unknown')}")
            return self._rerun_for_registered_email(state, registered, checked)
        return self._ask_for_registered_email(state, checked)

    @staticmethod
    def _emails_already_checked(state: TicketState) -> list:
        """Emails looked up so far, sender first; always includes the one the tools just used."""
        checked = list(state.get("checked_emails") or [])
        current = state.get("lookup_email") or state.get("email", "")
        if current and current.lower() not in {c.lower() for c in checked}:
            checked.append(current)
        return checked

    @staticmethod
    def _first_registered_body_email(state: TicketState, checked: list) -> str | None:
        """First email in the ticket body that has an iGOT account (appends each one checked
        to `checked`). Raises when a lookup fails."""
        for candidate in _extract_body_emails(state.get("message", ""), exclude=checked):
            user = find_registered_user_by_email(candidate)
            checked.append(candidate)
            if user:
                return candidate
        return None

    def _ask_for_registered_email(self, state: TicketState, checked: list) -> TicketState:
        """No account found for any email: ask for the registered email (and the course/
        program/event name when the ticket gives none), naming the LAST email checked."""
        sender = state.get("email", "")
        last = checked[-1] if checked else sender
        from_body = last.lower() != sender.lower()
        ask_item = self._item_name_missing(state)
        logger.info(
            f"[{self.CATEGORY}] decide: no registered email found ({len(checked)} checked) — "
            f"asking for registered email. ticket={state.get('ticket_id', 'unknown')}"
        )
        who = "Sender email and the email in the ticket body are" if from_body else "Sender email is"
        asked = "registered email and the course/program/event name (none given)" if ask_item else "registered email"
        step = _plan_step(
            state.get("ticket_id", "unknown"),
            f"{self.CATEGORY}/decide_node",
            f"Attempt {state.get('retry_count', 0) + 1}: outcome='needs_clarification'. "
            f"{who} not registered on iGOT; enrollment could not be verified. Asked user for {asked}.",
            outcome="needs_clarification",
            is_unregistered=True,
            emails_checked=len(checked),
            asked_item_name=ask_item,
        )
        return {
            **state,
            "checked_emails":      checked,
            "is_resolved":         True,
            "needs_clarification": True,
            "escalated_to_human":  False,
            "partial_match":       False,
            "resolution_draft":    build_unregistered_content_email(
                last,
                from_body=from_body,
                ask_item_name=ask_item,
                item=_ITEM_NOUN.get(state.get("sub_category"), "course or program"),
            ),
            "retry_count":         state.get("retry_count", 0) + 1,
            "graph_plan":          list(state.get("graph_plan") or []) + [step],
        }

    def _rerun_for_registered_email(self, state: TicketState, email: str, checked: list) -> TicketState:
        """Send the flow back to plan_node for the registered account the user named."""
        step = _plan_step(
            state.get("ticket_id", "unknown"),
            f"{self.CATEGORY}/decide_node",
            "Sender email not registered; email stated in the ticket body is registered — re-checking enrollment for it.",
            outcome="retry",
            used_body_email=True,
        )
        return {
            **state,
            "lookup_email":   email,
            "checked_emails": checked,
            # Drop the unregistered result: it would re-trigger this branch and mislead the planner.
            "tool_results":   [],
            "is_resolved":    False,
            "retry_count":    state.get("retry_count", 0) + 1,
            "graph_plan":     list(state.get("graph_plan") or []) + [step],
        }

    def _escalate_lookup_failure(self, state: TicketState, checked: list) -> TicketState:
        reason = "The sender email is not registered and the registration lookup for the email in the ticket body failed."
        step = _plan_step(
            state.get("ticket_id", "unknown"),
            f"{self.CATEGORY}/decide_node",
            f"Attempt {state.get('retry_count', 0) + 1}: outcome='escalate'. {reason}",
            outcome="escalate",
        )
        return {
            **state,
            "checked_emails":      checked,
            "api_failure":         True,
            "is_resolved":         True,
            "needs_clarification": False,
            "escalated_to_human":  True,
            "handoff_reason":      reason,
            "partial_match":       False,
            "retry_count":         state.get("retry_count", 0) + 1,
            "graph_plan":          list(state.get("graph_plan") or []) + [step],
        }

    # ── Greeting name fix — same pattern as the other real subgraphs ─────────

    def execute_node(self, state: TicketState) -> TicketState:
        result = super().execute_node(state)
        first_name = self._extract_first_name(result.get("tool_results") or [])
        if first_name:
            result = {**result, "user_first_name": first_name}
        return result

    _NAME_SOURCE_TOOLS = ("get_user_eligibility_profile", "get_user_details")

    def _extract_first_name(self, tool_results: list) -> str | None:
        for r in reversed(tool_results):
            if r.get("tool") not in self._NAME_SOURCE_TOOLS:
                continue
            try:
                data = json.loads(r["summary"])
            except Exception:
                continue
            first_name = data.get("first_name") or data.get("firstName")
            if first_name:
                return first_name
        return None


# Singleton — compiled once at import time
content_related_subgraph = ContentRelatedSubgraph().build()
