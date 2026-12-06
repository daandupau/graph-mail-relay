#!/usr/bin/python3

import argparse
import email.policy
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from email.parser import BytesParser

ENV_FILE = "/etc/postfix/transports/graph-mail-relay.env"


def load_env_file(path):
    if not os.path.isfile(path):
        raise RuntimeError("Missing credential file: " + path)

    values = {}
    with open(path, "r", encoding="utf-8") as env_file:
        for line in env_file:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, separator, value = line.partition("=")
            if separator:
                values[key.strip()] = value.strip().strip("\"'")
    return values


def get_message(message):
    html = None
    text = None

    if message.is_multipart():
        for part in message.walk():
            if part.is_multipart():
                continue
            content_type = part.get_content_type()
            if content_type not in ("text/plain", "text/html"):
                continue
            try:
                content = part.get_content()
            except (LookupError, UnicodeDecodeError):
                content = part.get_payload(decode=True)
                if content is not None:
                    content = content.decode(part.get_content_charset() or "utf-8", errors="replace")
            if content_type == "text/html" and html is None:
                html = content
            if content_type == "text/plain" and text is None:
                text = content
    else:
        content_type = message.get_content_type()
        try:
            content = message.get_content()
        except (LookupError, UnicodeDecodeError):
            content = message.get_payload(decode=True)
            if content is not None:
                content = content.decode(message.get_content_charset() or "utf-8", errors="replace")
        if content_type == "text/html":
            html = content
        else:
            text = content

    return text, html


def get_access_token(config):
    tenant_id = config["GRAPH_TENANT_ID"]
    token_url = "https://login.microsoftonline.com/{}/oauth2/v2.0/token".format(tenant_id)
    form = urllib.parse.urlencode({
        "client_id": config["GRAPH_CLIENT_ID"],
        "client_secret": config["GRAPH_CLIENT_SECRET"],
        "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials",
    }).encode("ascii")

    request = urllib.request.Request(token_url, data=form, method="POST")
    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not result.get("access_token"):
        raise RuntimeError("Microsoft identity platform did not return an access token")
    return result["access_token"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--recipient", action="append", required=True)
    args = parser.parse_args()

    config = load_env_file(ENV_FILE)
    required = ("GRAPH_TENANT_ID", "GRAPH_CLIENT_ID", "GRAPH_CLIENT_SECRET", "GRAPH_SENDER")
    missing = [name for name in required if not config.get(name)]
    if missing:
        raise RuntimeError("Missing Graph settings: " + ", ".join(missing))

    message = BytesParser(policy=email.policy.default).parse(sys.stdin.buffer)
    text, html = get_message(message)
    subject = str(message.get("Subject") or "Message from Postfix").strip()[:255]

    recipients = []
    for address in args.recipient:
        address = address.strip()
        if address and address not in recipients:
            recipients.append(address)
    if not recipients:
        raise RuntimeError("No recipients supplied")

    content = html if html else text or ""
    payload = {
        "message": {
            "subject": subject,
            "body": {
                "contentType": "HTML" if html else "Text",
                "content": content,
            },
            "toRecipients": [
                {"emailAddress": {"address": address}} for address in recipients
            ],
        },
        "saveToSentItems": False,
    }

    token = get_access_token(config)
    sender = urllib.parse.quote(config["GRAPH_SENDER"], safe="")
    graph_url = "https://graph.microsoft.com/v1.0/users/{}/sendMail".format(sender)
    request = urllib.request.Request(
        graph_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status not in (202, 200):
                raise RuntimeError("Microsoft Graph returned HTTP " + str(response.status))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")[:4000]
        print("Microsoft Graph failed: HTTP {}: {}".format(error.code, body), file=sys.stderr)
        return 1
    except Exception as error:
        print("Microsoft Graph failed: {!r}".format(error), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
