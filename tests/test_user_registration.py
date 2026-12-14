"""Tests for the shared 'email is not registered on iGOT' signal (KB-16592)."""
import json

import pytest

from app.core.utils.user_registration import (
    USER_NOT_REGISTERED_STATUS,
    any_user_not_registered,
    is_user_not_registered,
    user_not_registered_result,
)


class TestUserNotRegisteredResult:
    def test_shape(self):
        out = json.loads(user_not_registered_result())

        assert out["found"] is False
        assert out["status"] == USER_NOT_REGISTERED_STATUS == "user_not_registered"
        assert out["user_registered"] is False
        assert "NOT a 'no enrollment' result" in out["message"]
        assert "error" not in out  # an `error` key would be misread as an API failure

    def test_extra_fields_are_merged(self):
        out = json.loads(user_not_registered_result(course_id="c1"))

        assert out["course_id"] == "c1"
        assert out["user_registered"] is False


class TestIsUserNotRegistered:
    def test_true_for_marker_result(self):
        assert is_user_not_registered(user_not_registered_result()) is True

    @pytest.mark.parametrize("payload", [
        json.dumps({"found": False, "message": "No enrollments found"}),
        json.dumps({"user_registered": True}),
        json.dumps({"status": "error"}),
        json.dumps(["user_registered", False]),   # valid JSON, but not a dict
        json.dumps("user_registered"),
    ])
    def test_false_for_other_results(self, payload):
        assert is_user_not_registered(payload) is False

    @pytest.mark.parametrize("payload", ["not json", "", None])
    def test_false_for_unparseable_or_missing(self, payload):
        assert is_user_not_registered(payload) is False


class TestAnyUserNotRegistered:
    def test_true_when_any_result_is_unregistered(self):
        results = [
            {"tool": "get_user_events", "summary": json.dumps({"found": True})},
            {"tool": "get_user_enrollments", "summary": user_not_registered_result()},
        ]
        assert any_user_not_registered(results) is True

    def test_false_when_all_registered(self):
        results = [{"tool": "t", "summary": json.dumps({"found": True})}]
        assert any_user_not_registered(results) is False

    @pytest.mark.parametrize("results", [None, []])
    def test_false_for_empty_results(self, results):
        assert any_user_not_registered(results) is False

    def test_result_without_summary_is_ignored(self):
        assert any_user_not_registered([{"tool": "t"}]) is False
