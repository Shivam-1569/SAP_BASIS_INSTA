"""Refresh the 60-day Instagram token and write it back to the GitHub secret."""
import os
import subprocess
import sys

import requests

r = requests.get("https://graph.instagram.com/refresh_access_token", timeout=60, params={
    "grant_type": "ig_refresh_token", "access_token": os.environ["IG_ACCESS_TOKEN"]})
if not r.ok:
    sys.exit(f"Refresh failed {r.status_code}: {r.text}")
data = r.json()
print(f"Token refreshed, valid for {data['expires_in'] // 86400} more days")

subprocess.run(
    ["gh", "secret", "set", "IG_ACCESS_TOKEN", "--repo", os.environ["GITHUB_REPOSITORY"]],
    input=data["access_token"], text=True, check=True,
    env={**os.environ, "GH_TOKEN": os.environ["GH_PAT"]})
