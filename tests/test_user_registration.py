"""Tests for the shared 'email is not registered on iGOT' signal (KB-16592)."""
import json

import pytest

from unittest.mock import MagicMock, patch

from app.core.utils.user_registration import (
    USER_NOT_REGISTERED_STATUS,
    any_user_not_registered,
    account_email,
    find_registered_user,
    find_registered_user_by_email,
    find_registered_user_by_mobile,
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


class TestFindRegisteredUserByEmail:
    @staticmethod
    def _resp(content):
        r = MagicMock()
        r.json.return_value = {"result": {"response": {"content": content}}}
        return r

    @patch("app.core.utils.user_registration.requests.post")
    def test_returns_first_user_and_filters_by_email(self, post):
        post.return_value = self._resp([{"id": "u1"}, {"id": "u2"}])

        assert find_registered_user_by_email("a@x.com") == {"id": "u1"}
        assert post.call_args.kwargs["json"] == {"request": {"filters": {"email": "a@x.com"}}}

    @patch("app.core.utils.user_registration.requests.post")
    def test_none_when_no_match(self, post):
        post.return_value = self._resp([])

        assert find_registered_user_by_email("a@x.com") is None

    @patch("app.core.utils.user_registration.requests.post")
    def test_none_when_record_has_no_id(self, post):
        post.return_value = self._resp([{"firstName": "A"}])

        assert find_registered_user_by_email("a@x.com") is None

    @patch("app.core.utils.user_registration.requests.post")
    def test_api_failure_raises_instead_of_reporting_unregistered(self, post):
        post.side_effect = RuntimeError("boom")

        with pytest.raises(RuntimeError):
            find_registered_user_by_email("a@x.com")


class TestFindRegisteredUserByMobile:
    @patch("app.core.utils.user_registration.requests.post")
    def test_filters_on_last_ten_digits_of_phone(self, post):
        post.return_value = TestFindRegisteredUserByEmail._resp([{"id": "u1"}])

        assert find_registered_user_by_mobile("+91 98765-43210") == {"id": "u1"}
        assert post.call_args.kwargs["json"] == {"request": {"filters": {"phone": "9876543210"}}}

    @patch("app.core.utils.user_registration.requests.post")
    def test_none_when_no_match(self, post):
        post.return_value = TestFindRegisteredUserByEmail._resp([])

        assert find_registered_user_by_mobile("9876543210") is None

    @patch("app.core.utils.user_registration.requests.post")
    def test_api_failure_raises(self, post):
        post.side_effect = RuntimeError("boom")

        with pytest.raises(RuntimeError):
            find_registered_user_by_mobile("9876543210")


class TestFindRegisteredUserDispatch:
    @patch("app.core.utils.user_registration.requests.post")
    def test_email_uses_email_filter(self, post):
        post.return_value = TestFindRegisteredUserByEmail._resp([])
        find_registered_user("a@x.com")

        assert post.call_args.kwargs["json"]["request"]["filters"] == {"email": "a@x.com"}

    @patch("app.core.utils.user_registration.requests.post")
    def test_mobile_uses_phone_filter(self, post):
        post.return_value = TestFindRegisteredUserByEmail._resp([])
        find_registered_user("9876543210")

        assert post.call_args.kwargs["json"]["request"]["filters"] == {"phone": "9876543210"}


class TestAccountEmail:
    def test_reads_primary_email(self):
        assert account_email({"profileDetails": {"personalDetails": {"primaryEmail": "p@x.com"}}}) == "p@x.com"

    def test_falls_back_to_top_level_email(self):
        assert account_email({"email": "t@x.com"}) == "t@x.com"

    @pytest.mark.parametrize("user", [{}, {"profileDetails": None}, {"profileDetails": {"personalDetails": None}}])
    def test_empty_when_no_email(self, user):
        assert account_email(user) == ""
