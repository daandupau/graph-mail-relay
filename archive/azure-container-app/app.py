import json
import os
import sys
from html import escape

from aiohttp import web
from azure.identity import ManagedIdentityCredential

PORT = int(os.getenv("PORT", "8080") or "8080")
GRAPH_SCOPE = "https://graph.microsoft.com/.default"
GRAPH_SEND_PATH = "/sendMail"

DEFAULT_SENDER = os.getenv("GRAPH_SENDER", "").strip()
DEFAULT_TO = os.getenv("GRAPH_DEFAULT_TO", "").strip()
MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES", str(1024 * 1024)))

if not DEFAULT_SENDER:
    print("GRAPH_SENDER is required", file=sys.stderr)
    raise SystemExit(1)

credential = ManagedIdentityCredential()


def recipients(value):
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        raise ValueError("recipients must be an email address or a list")

    result = []
    seen = set()
    for address in value:
        if not isinstance(address, str):
            raise ValueError("recipient addresses must be strings")
        address = address.strip()
        if address and address not in seen:
            seen.add(address)
            result.append({"emailAddress": {"address": address}})
    return result


async def sendmail(request):
    try:
        raw = await request.read()
        if len(raw) > MAX_BODY_BYTES:
            return web.json_response({"error": "request too large"}, status=413)

        body = json.loads(raw.decode("utf-8"))
        subject = str(body.get("subject") or "Message from Authelia").strip()[:255]
        text = body.get("text")
        html = body.get("html")

        if not isinstance(text, str) and not isinstance(html, str):
            return web.json_response({"error": "text or html is required"}, status=400)

        to = recipients(body.get("to") or DEFAULT_TO)
        cc = recipients(body.get("cc"))
        bcc = recipients(body.get("bcc"))
        if not to:
            return web.json_response({"error": "to is required"}, status=400)

        content_type = "HTML" if isinstance(html, str) else "Text"
        content = html if content_type == "HTML" else text

        message = {
            "subject": subject,
            "body": {"contentType": content_type, "content": content},
            "toRecipients": to,
        }
        if cc:
            message["ccRecipients"] = cc
        if bcc:
            message["bccRecipients"] = bcc

        token = credential.get_token(GRAPH_SCOPE).token
        sender = str(body.get("sender") or DEFAULT_SENDER).strip()
        if not sender:
            return web.json_response({"error": "sender is required"}, status=400)

        url = f"https://graph.microsoft.com/v1.0/users/{sender}/sendMail"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        payload = {"message": message, "saveToSentItems": False}

        async with request.app["http"].post(url, headers=headers, json=payload) as response:
            response_body = await response.text()
            if response.status not in (200, 202):
                return web.json_response(
                    {"error": "Microsoft Graph rejected the message", "status": response.status, "details": response_body[:4000]},
                    status=502,
                )

        return web.json_response({"ok": True})
    except json.JSONDecodeError:
        return web.json_response({"error": "invalid JSON"}, status=400)
    except ValueError as error:
        return web.json_response({"error": str(error)}, status=400)
    except Exception as error:
        print(f"send failed: {error!r}", file=sys.stderr)
        return web.json_response({"error": "internal relay error"}, status=500)


async def health(request):
    return web.json_response({"status": "ok"})


async def startup(app):
    app["http"] = __import__("aiohttp").ClientSession(timeout=__import__("aiohttp").ClientTimeout(total=30))


async def cleanup(app):
    await app["http"].close()


app = web.Application(client_max_size=MAX_BODY_BYTES)
app.on_startup.append(startup)
app.on_cleanup.append(cleanup)
app.router.add_get("/health", health)
app.router.add_post("/send", sendmail)

web.run_app(app, host="0.0.0.0", port=PORT)
