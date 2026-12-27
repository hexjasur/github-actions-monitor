import asyncio
import hashlib
import hmac
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api import webhook  # noqa: E402

SECRET = "test-secret"


def payload(conclusion="failure", action="completed"):
    return {
        "action": action,
        "repository": {"full_name": "octo/demo"},
        "workflow_run": {"id": 1, "name": "CI", "conclusion": conclusion, "html_url": "https://example.test/1"},
    }


def call(data, event="workflow_run", secret=SECRET, method="POST"):
    body = json.dumps(data).encode()
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    sent = []

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": method,
        "headers": [(b"x-hub-signature-256", signature.encode()), (b"x-github-event", event.encode())],
    }
    asyncio.run(webhook.app(scope, receive, send))
    return sent[0]["status"]


class WebhookTest(unittest.TestCase):
    def setUp(self):
        patches = [
            mock.patch.dict(os.environ, {"WEBHOOK_SECRET": SECRET}),
            mock.patch.object(webhook.main, "NOTIFY_ON_SUCCESS", False),
            mock.patch.object(webhook.main, "get_failed_step_details", return_value="Job: test"),
            mock.patch.object(webhook.main, "send_telegram", return_value=True),
            mock.patch.object(webhook, "analyze_run", return_value="SABAB: <x>"),
        ]
        mocks = [p.start() for p in patches]
        self.telegram = mocks[3]
        self.addCleanup(mock.patch.stopall)
        # Lokalda Vercel konteksti yo'q: fon vazifasini yig'ib, o'zimiz bajaramiz
        self.tasks = []
        mock.patch.object(webhook, "wait_until", self.tasks.append).start()

    def test_failure_sends_alert_then_analysis(self):
        self.assertEqual(call(payload()), 202)
        self.assertEqual(self.telegram.call_count, 1)
        asyncio.run(self.tasks[0])
        self.assertEqual(self.telegram.call_count, 2)
        self.assertIn("SABAB: &lt;x&gt;", self.telegram.call_args.args[0])

    def test_bad_signature_is_rejected(self):
        self.assertEqual(call(payload(), secret="wrong"), 401)
        self.telegram.assert_not_called()

    def test_missing_secret_fails_closed(self):
        with mock.patch.dict(os.environ, {"WEBHOOK_SECRET": ""}):
            self.assertEqual(call(payload()), 500)
        self.telegram.assert_not_called()

    def test_ignored_events(self):
        self.assertEqual(call(payload("success")), 200)
        self.assertEqual(call(payload(action="requested")), 200)
        self.assertEqual(call({}, event="ping"), 200)
        self.telegram.assert_not_called()

    def test_telegram_error_returns_502(self):
        self.telegram.return_value = False
        self.assertEqual(call(payload()), 502)
        self.assertEqual(self.tasks, [])

    def test_bad_payload(self):
        self.assertEqual(call({"action": "completed"}), 400)


if __name__ == "__main__":
    unittest.main()
