# Identity Theft - GNU GPL v3; see LICENSE and NOTICE.
"""Dispatch app HTTP handlers in memory for the embedded desktop window."""
import io
import html
import re
from dataclasses import dataclass


class _MemoryStream(io.BytesIO):
    def close(self):
        self.flush()


class _MemorySocket:
    def __init__(self, request):
        self.request = _MemoryStream(request)
        self.response = _MemoryStream()

    def makefile(self, mode, buffering=-1):
        return self.request if mode.startswith("r") else self.response

    def close(self):
        pass


class _MemoryServer:
    def __init__(self, port):
        self.server_address = ("127.0.0.1", port)


@dataclass(frozen=True)
class Response:
    status: int
    headers: tuple
    body: bytes


def dispatch(handler, method, target, body=b"", headers=None, port=7283, token=""):
    """Run one GET or POST through the app's existing handler without opening a network socket."""
    method = str(method).upper()
    if method not in ("GET", "POST"):
        return Response(405, (("Content-Type", "application/json; charset=utf-8"),),
                        b'{"error":"method_not_allowed"}')
    if not isinstance(target, str) or not target.startswith("/") or re.search(r"[\r\n\x00]", target):
        return Response(400, (("Content-Type", "application/json; charset=utf-8"),),
                        b'{"error":"bad_request"}')
    if not isinstance(body, bytes):
        raise TypeError("embedded request body must be bytes")

    supplied = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    lines = [
        "%s %s HTTP/1.1" % (method, target),
        "Host: 127.0.0.1:%d" % port,
        "Origin: http://127.0.0.1:%d" % port,
        "Connection: close",
        "Content-Length: %d" % len(body),
    ]
    for name in ("content-type", "accept-language"):
        if supplied.get(name):
            lines.append("%s: %s" % (name.title(), supplied[name]))
    if token:
        lines.append("X-SaveGarage-Token: %s" % token)
    request = ("\r\n".join(lines) + "\r\n\r\n").encode("iso-8859-1") + body
    connection = _MemorySocket(request)

    class MemoryHandler(handler):
        wbufsize = 1

    MemoryHandler(connection, ("127.0.0.1", 0), _MemoryServer(port))
    raw = connection.response.getvalue()
    head, separator, response_body = raw.partition(b"\r\n\r\n")
    if not separator:
        return Response(502, (), b"embedded handler returned an invalid response")
    status_line, *header_lines = head.split(b"\r\n")
    try:
        status = int(status_line.split(b" ", 2)[1])
        parsed_headers = tuple(
            (name.decode("iso-8859-1"), value.decode("iso-8859-1").strip())
            for line in header_lines
            if b":" in line
            for name, value in (line.split(b":", 1),)
        )
    except (IndexError, ValueError):
        return Response(502, (), b"embedded handler returned an invalid response")
    return Response(status, parsed_headers, response_body)


def encode_api_response(response):
    """Wrap API metadata for Qt's custom scheme, which otherwise reports every reply as HTTP 200."""
    import json
    import struct

    headers = [
        (name, value) for name, value in response.headers
        if name.lower() not in ("connection", "content-length", "transfer-encoding")
    ]
    metadata = json.dumps(
        {"status": response.status, "headers": headers},
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode("ascii")
    return b"ITR1" + struct.pack(">I", len(metadata)) + metadata + response.body


def encode_html_response(response):
    """Keep the HTTP page policy when Qt serves the page from its headerless URL-scheme API."""
    content_type = next(
        (value for name, value in response.headers if name.lower() == "content-type"),
        "",
    )
    policy = next(
        (value for name, value in response.headers if name.lower() == "content-security-policy"),
        "",
    )
    if response.status != 200 or not content_type.lower().startswith("text/html") or not policy:
        return response.body
    # CSP forbids frame-ancestors and sandbox in policies delivered through a meta element.
    meta_policy = "; ".join(
        directive.strip() for directive in policy.split(";")
        if directive.strip() and directive.strip().split(None, 1)[0].lower()
        not in ("frame-ancestors", "sandbox", "report-uri", "report-to")
    )
    meta = ('<meta http-equiv="Content-Security-Policy" content="%s">' % html.escape(meta_policy, quote=True)).encode("ascii")
    match = re.search(rb"<head(?:\s[^>]*)?>", response.body, re.IGNORECASE)
    if not match:
        return response.body
    return response.body[:match.end()] + meta + response.body[match.end():]
