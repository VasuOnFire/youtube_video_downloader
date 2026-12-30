import unittest
from http.cookies import SimpleCookie
from unittest.mock import patch

from fastapi import HTTPException, Response
from starlette.requests import Request

from app import main


def request_with_scheme(scheme: str = "https") -> Request:
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": scheme,
        "path": "/api/auth/login",
        "raw_path": b"/api/auth/login",
        "query_string": b"",
        "headers": [],
        "server": ("testserver", 443 if scheme == "https" else 80),
        "client": ("testclient", 12345),
    })


class AuthenticationTests(unittest.TestCase):
    def login(self, password: str, configured_password: str) -> Response:
        response = Response()
        with patch.object(main, "APP_PASSWORD", configured_password), patch.object(
            main, "APP_SESSION_SECRET", "test-session-secret"
        ):
            main.login(main.LoginRequest(password=password), request_with_scheme(), response)
        return response

    def test_accepts_ascii_password(self):
        response = self.login("ascii-password", "ascii-password")
        self.assertIn("ydp_session=", response.headers["set-cookie"])

    def test_accepts_unicode_password(self):
        response = self.login("päss🔐word", "päss🔐word")
        self.assertIn("ydp_session=", response.headers["set-cookie"])

    def test_rejects_incorrect_password(self):
        with self.assertRaises(HTTPException) as raised:
            self.login("incorrect-password", "correct-password")
        self.assertEqual(raised.exception.status_code, 401)

    def test_missing_password_configuration_fails_safely(self):
        with patch.object(main, "APP_PASSWORD", None), patch.object(
            main, "APP_SESSION_SECRET", "test-session-secret"
        ):
            with self.assertRaises(HTTPException) as raised:
                main.login(
                    main.LoginRequest(password="any-password"),
                    request_with_scheme(),
                    Response(),
                )
        self.assertEqual(raised.exception.status_code, 503)

    def test_session_cookie_is_restricted_to_https(self):
        response = Response()
        with patch.object(main, "APP_PASSWORD", "ascii-password"), patch.object(
            main, "APP_SESSION_SECRET", "test-session-secret"
        ):
            main.login(
                main.LoginRequest(password="ascii-password"),
                request_with_scheme(),
                response,
            )
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("secure", cookie)
        self.assertIn("samesite=strict", cookie)
        parsed = SimpleCookie()
        parsed.load(response.headers["set-cookie"])
        with patch.object(main, "APP_PASSWORD", "ascii-password"), patch.object(
            main, "APP_SESSION_SECRET", "test-session-secret"
        ):
            self.assertTrue(main._valid_session(parsed["ydp_session"].value))


if __name__ == "__main__":
    unittest.main()
