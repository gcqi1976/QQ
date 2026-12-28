#!/usr/bin/env python3
"""Trigger the 'Generate playlist manually' GitHub Actions workflow from an external scheduler.

Usage:
    set GITHUB_TOKEN=ghp_xxx
    python scripts/trigger_update.py

Environment variables:
    GITHUB_TOKEN       (required) Personal access token with Actions:write (fine-grained)
                                  or 'repo' scope (classic PAT)
    GITHUB_REPOSITORY  (optional) Defaults to gcqi1976/QQ

Optional arguments:
    --repo OWNER/REPO  Override repository
    --workflow FILE    Workflow file name, default: main.yml
    --ref BRANCH       Branch to run on, default: master
    --insecure         Skip TLS certificate verification (for local proxy environments)

Windows Task Scheduler example (run daily at 06:00 and 18:00):
    schtasks /Create /TN "IPTV-API Update" /SC DAILY /ST 06:00 ^
      /TR "\"C:\\Path\\To\\python.exe\" \"G:\\Path\\To\\QQ\\scripts\\trigger_update.py\""

Note: A classic PAT with 'repo' scope expires and must be rotated periodically;
      a fine-grained PAT scoped to this repository with 'Actions: write' is recommended.
"""

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from datetime import datetime

DEFAULT_REPO = "gcqi1976/QQ"
DEFAULT_WORKFLOW = "main.yml"
DEFAULT_REF = "master"
API_URL = "https://api.github.com"


def trigger(repo: str, workflow: str, ref: str, token: str, insecure: bool = False) -> int:
    url = f"{API_URL}/repos/{repo}/actions/workflows/{workflow}/dispatches"
    payload = json.dumps({"ref": ref}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "iptv-api-external-scheduler",
        },
        method="POST",
    )
    context = ssl._create_unverified_context() if insecure else None
    try:
        with urllib.request.urlopen(request, timeout=30, context=context) as response:
            print(f"[{datetime.now().isoformat(timespec='seconds')}] "
                  f"Dispatched {repo} / {workflow} @ {ref} -> HTTP {response.status}")
            return 0
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"[{datetime.now().isoformat(timespec='seconds')}] "
              f"Failed: HTTP {exc.code} {body}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        is_cert_error = isinstance(exc.reason, ssl.SSLError) or "certificate" in str(exc.reason).lower()
        if is_cert_error and not insecure:
            print("TLS certificate check failed; retrying with verification disabled.",
                  file=sys.stderr)
            return trigger(repo, workflow, ref, token, True)
        print(f"[{datetime.now().isoformat(timespec='seconds')}] "
              f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"[{datetime.now().isoformat(timespec='seconds')}] "
              f"Error: {exc}", file=sys.stderr)
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Trigger GitHub Actions workflow_dispatch")
    parser.add_argument("--repo", default=os.getenv("GITHUB_REPOSITORY", DEFAULT_REPO))
    parser.add_argument("--workflow", default=DEFAULT_WORKFLOW)
    parser.add_argument("--ref", default=DEFAULT_REF)
    parser.add_argument("--token", default=os.getenv("GITHUB_TOKEN", ""))
    parser.add_argument("--insecure", action="store_true",
                        help="skip TLS verification (use only behind a local proxy)")
    args = parser.parse_args()

    if not args.token:
        print("Error: GITHUB_TOKEN is not set. Create a PAT with Actions:write permission.",
              file=sys.stderr)
        return 2

    return trigger(args.repo, args.workflow, args.ref, args.token, args.insecure)


if __name__ == "__main__":
    sys.exit(main())
