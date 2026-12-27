"""GitHub `workflow_run` webhook'ini qabul qiluvchi Vercel funksiyasi (ASGI)."""
import asyncio
import hashlib
import hmac
import html
import json
import os
import sys

from vercel.functions import wait_until

# main.py va ai.py loyiha ildizida
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main  # noqa: E402
from ai import analyze_run  # noqa: E402

FAILED = ("failure", "timed_out", "startup_failure")


def valid_signature(secret: str, body: bytes, signature: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), signature.encode())


def send_analysis(repo: str, run: dict):
    """AI tahlili sekin, shuning uchun asosiy xabardan keyin alohida yuboriladi."""
    analysis = analyze_run(repo, run, main.get_headers())
    if not analysis:
        return
    esc = lambda v: html.escape(str(v), quote=True)
    main.send_telegram(
        f"💡 <b>AI tahlili:</b> <code>{esc(repo)}</code> / <code>{esc(run.get('name'))}</code>\n\n"
        f"{esc(analysis[:2500])}\n\n"
        f'🔗 <a href="{esc(run.get("html_url"))}">Loglarni ochish</a>'
    )


async def handle_event(event: str, payload: dict) -> tuple[int, str]:
    if event == "ping":
        return 200, "pong"
    if event != "workflow_run" or payload.get("action") != "completed":
        return 200, "ignored"

    run = payload["workflow_run"]
    repo = payload["repository"]["full_name"]
    conclusion = run.get("conclusion")
    failed = conclusion in FAILED
    notify_success = conclusion == "success" and main.NOTIFY_ON_SUCCESS
    if not (failed or notify_success):
        return 200, "ignored"

    step = ""
    if failed:
        step = await asyncio.to_thread(main.get_failed_step_details, repo, run["id"])
    sent = await asyncio.to_thread(
        main.send_telegram, main.build_message(repo, run, step, "")
    )
    if not sent:
        # GitHub'da "failed delivery" bo'lib ko'rinadi, u yerdan Redeliver qilish mumkin
        return 502, "telegram error"

    wait_until(asyncio.to_thread(send_analysis, repo, run))
    return 202, "accepted"


async def process(method: str, headers: dict, body: bytes) -> tuple[int, str]:
    if method == "GET":
        return 200, "ok"
    if method != "POST":
        return 405, "method not allowed"

    secret = os.getenv("WEBHOOK_SECRET", "").strip()
    if not secret:
        return 500, "WEBHOOK_SECRET is not set"
    if not valid_signature(secret, body, headers.get("x-hub-signature-256", "")):
        return 401, "bad signature"

    try:
        payload = json.loads(body)
        return await handle_event(headers.get("x-github-event", ""), payload)
    except (ValueError, KeyError, TypeError, AttributeError):
        return 400, "bad payload"


async def app(scope, receive, send):
    if scope["type"] != "http":
        return
    body = b""
    while True:
        message = await receive()
        body += message.get("body", b"")
        if not message.get("more_body"):
            break
    headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
    status, text = await process(scope["method"], headers, body)
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [(b"content-type", b"text/plain; charset=utf-8")],
    })
    await send({"type": "http.response.body", "body": text.encode()})
