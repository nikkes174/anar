from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

from flask import Flask, abort, request


def _hostname(value: str) -> str:
    try:
        return (urlsplit(f"//{value}").hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def _allowed_hosts(app: Flask, application: str) -> set[str]:
    domain_key = "PUBLIC_DOMAIN" if application == "public" else "ADMIN_DOMAIN"
    host_key = "PUBLIC_HOST" if application == "public" else "ADMIN_HOST"
    hosts = set()
    if app.config.get(domain_key):
        hosts.add(str(app.config[domain_key]).lower().rstrip("."))
    else:
        hosts.add(str(app.config[host_key]).lower().rstrip("."))
        if app.config["APP_ENV"] != "production":
            hosts.update({"localhost", "127.0.0.1", "::1"})
    return hosts


def origin_is_allowed(app: Flask, application: str) -> bool:
    origin = request.headers.get("Origin")
    if not origin:
        return True
    try:
        parsed = urlsplit(origin)
    except ValueError:
        return False
    secure_required = app.config["APP_ENV"] == "production"
    if parsed.scheme not in ({"https"} if secure_required else {"http", "https"}):
        return False
    return bool(parsed.netloc and parsed.hostname and parsed.hostname.lower().rstrip(".") in _allowed_hosts(app, application))


def client_ip(app: Flask, remote_addr: str | None, forwarded_for: str | None) -> str:
    if not remote_addr:
        return "unknown"
    try:
        peer = ipaddress.ip_address(remote_addr)
    except ValueError:
        return "unknown"

    hops = int(app.config.get("TRUSTED_PROXY_HOPS", 0))
    if hops <= 0:
        return peer.compressed
    try:
        configured = app.config.get("TRUSTED_PROXY_CIDRS", ())
        cidrs = configured.split(",") if isinstance(configured, str) else configured
        trusted_networks = tuple(
            ipaddress.ip_network(value, strict=False)
            for value in cidrs
        )
    except ValueError:
        return peer.compressed
    if not any(peer.version == network.version and peer in network for network in trusted_networks):
        return peer.compressed
    if not forwarded_for or len(forwarded_for) > 512:
        return peer.compressed
    forwarded = [item.strip() for item in forwarded_for.split(",")]
    if len(forwarded) < hops:
        return peer.compressed
    try:
        return ipaddress.ip_address(forwarded[-hops]).compressed
    except ValueError:
        return peer.compressed


def install_security(app: Flask, application: str) -> None:
    @app.before_request
    def validate_host_and_origin():
        if _hostname(request.host) not in _allowed_hosts(app, application):
            abort(400)
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not origin_is_allowed(app, application):
            abort(403)

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data:; connect-src 'self'; "
            "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        )
        if app.config["APP_ENV"] == "production":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if application == "admin" or request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response
