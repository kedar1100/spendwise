#!/usr/bin/env python3
"""Trigger a Render deploy for an exact commit and optionally wait for it.

Required environment variable:
    RENDER_DEPLOY_HOOK_URL

Optional (enables deploy polling through the Render API):
    RENDER_API_KEY
    RENDER_SERVICE_ID
    GITHUB_SHA                    commit SHA appended as ?ref=...
    RENDER_DEPLOY_TIMEOUT_SECONDS default 900
    RENDER_DEPLOY_POLL_SECONDS    default 10
"""

from __future__ import annotations

import json
import os
import sys
import time
from urllib import error, parse, request

API_BASE = "https://api.render.com/v1"
SUCCESS_STATUSES = {"live"}
FAILURE_STATUSES = {
    "build_failed",
    "update_failed",
    "pre_deploy_failed",
    "canceled",
    "deactivated",
}


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def with_ref(hook_url: str, ref: str | None) -> str:
    """Append Render's ref query parameter without breaking an existing ?key=..."""
    if not ref:
        return hook_url
    parts = parse.urlsplit(hook_url)
    query = dict(parse.parse_qsl(parts.query, keep_blank_values=True))
    query["ref"] = ref
    return parse.urlunsplit(
        (parts.scheme, parts.netloc, parts.path, parse.urlencode(query), parts.fragment)
    )


def http_json(
    url: str,
    *,
    method: str = "GET",
    token: str | None = None,
    body: dict | None = None,
) -> tuple[int, object]:
    headers = {"Accept": "application/json"}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = request.Request(url, data=data, headers=headers, method=method)
    with request.urlopen(req, timeout=30) as response:
        raw = response.read().decode("utf-8").strip()
        return response.status, json.loads(raw) if raw else {}


def unwrap_deploy(item: dict) -> dict:
    """Render list endpoints return either the deploy or {deploy: ..., cursor: ...}."""
    return item.get("deploy", item)


def latest_deploy(service_id: str, api_key: str) -> str | None:
    _, payload = http_json(
        f"{API_BASE}/services/{service_id}/deploys?limit=1", token=api_key
    )
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        items = payload.get("deploys", [])
    else:
        items = []
    if not items:
        return None
    return unwrap_deploy(items[0]).get("id")


def wait_for_deploy(service_id: str, deploy_id: str, api_key: str) -> None:
    timeout = int(os.getenv("RENDER_DEPLOY_TIMEOUT_SECONDS", "900"))
    interval = int(os.getenv("RENDER_DEPLOY_POLL_SECONDS", "10"))
    deadline = time.time() + timeout
    last_status = None

    while time.time() < deadline:
        _, payload = http_json(
            f"{API_BASE}/services/{service_id}/deploys/{deploy_id}", token=api_key
        )
        deploy = unwrap_deploy(payload) if isinstance(payload, dict) else {}
        status = deploy.get("status", "unknown")
        if status != last_status:
            print(f"Render deploy {deploy_id} status: {status}")
            last_status = status

        if status in SUCCESS_STATUSES:
            print("Render deploy is live.")
            return
        if status in FAILURE_STATUSES:
            fail(f"Render deploy {deploy_id} finished with status '{status}'.")

        time.sleep(interval)

    fail(f"Timed out after {timeout}s waiting for Render deploy {deploy_id}.")


def main() -> None:
    hook_url = os.getenv("RENDER_DEPLOY_HOOK_URL", "").strip()
    if not hook_url:
        print("RENDER_DEPLOY_HOOK_URL is not set; skipping deploy.")
        return

    target = with_ref(hook_url, os.getenv("GITHUB_SHA"))
    try:
        status, payload = http_json(target, method="POST")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        fail(f"Render deploy hook returned HTTP {exc.code}: {detail}")
    except error.URLError as exc:
        fail(f"Could not reach Render: {exc.reason}")

    deploy_id = None
    if isinstance(payload, dict):
        deploy_id = payload.get("deploy", {}).get("id")
    print(f"Render accepted the deploy request (HTTP {status}).")
    if deploy_id:
        print(f"Deploy ID: {deploy_id}")

    api_key = os.getenv("RENDER_API_KEY", "").strip()
    service_id = os.getenv("RENDER_SERVICE_ID", "").strip()
    if not api_key or not service_id:
        print(
            "RENDER_API_KEY/RENDER_SERVICE_ID not set; not waiting for the deploy. "
            "Track progress in the Render dashboard."
        )
        return

    if not deploy_id:
        deploy_id = latest_deploy(service_id, api_key)
    if not deploy_id:
        fail("Could not find a deploy ID to poll.")

    wait_for_deploy(service_id, deploy_id, api_key)


if __name__ == "__main__":
    main()
