"""Publish a rendered post (single or carousel) via the Instagram API with Instagram Login."""
import argparse
import datetime
import json
import os
import shutil
import sys
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
API = f"https://graph.facebook.com/{os.getenv('IG_API_VERSION', 'v25.0')}"


def call(method, path, **kw):
    headers = {"Authorization": f"Bearer {os.environ['IG_ACCESS_TOKEN']}"}
    r = requests.request(method, f"{API}/{path}", headers=headers, timeout=60, **kw)
    if not r.ok:
        sys.exit(f"Instagram API error {r.status_code}: {r.text}")
    return r.json()


def wait_ready(container_id, tries=40):
    for _ in range(tries):
        status = call("GET", container_id, params={"fields": "status_code"}).get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            sys.exit(f"Container {container_id} ended with status {status}")
        time.sleep(3)
    sys.exit(f"Container {container_id} not ready in time")


def image_url(slug, i):
    repo = os.environ["GITHUB_REPOSITORY"]
    branch = os.getenv("GITHUB_REF_NAME", "main")
    return f"https://raw.githubusercontent.com/{repo}/{branch}/public/{slug}/slide_{i}.jpg"


def build_caption(p):
    tags = p.get("hashtags") or CFG["hashtags_default"]
    tags = " ".join("#" + t.lstrip("#") for t in tags[:5])
    return f"{p['caption'].strip()}\n\n{tags}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    slug = ap.parse_args().slug

    qfile = ROOT / "content" / "queue" / f"{slug}.json"
    post = json.loads(qfile.read_text(encoding="utf-8"))
    count = len(list((ROOT / "public" / slug).glob("slide_*.jpg")))
    uid = os.getenv("IG_USER_ID") or "me"
    caption = build_caption(post)

    if count == 1:
        container = call("POST", f"{uid}/media", data={
            "image_url": image_url(slug, 1), "caption": caption,
            "alt_text": post["title"]})["id"]
    else:
        kids = [call("POST", f"{uid}/media", data={
            "image_url": image_url(slug, i), "is_carousel_item": "true"})["id"]
            for i in range(1, count + 1)]
        for k in kids:
            wait_ready(k)
        container = call("POST", f"{uid}/media", data={
            "media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption})["id"]

    wait_ready(container)
    media_id = call("POST", f"{uid}/media_publish", data={"creation_id": container})["id"]
    permalink = call("GET", media_id, params={"fields": "permalink"}).get("permalink", "")

    post["published"] = {"media_id": media_id, "permalink": permalink,
                         "at": datetime.datetime.utcnow().isoformat() + "Z"}
    (ROOT / "content" / "posted").mkdir(parents=True, exist_ok=True)
    (ROOT / "content" / "posted" / qfile.name).write_text(
        json.dumps(post, indent=2, ensure_ascii=False), encoding="utf-8")
    qfile.unlink()
    shutil.rmtree(ROOT / "public" / slug, ignore_errors=True)
    print(f"Published: {permalink}")


if __name__ == "__main__":
    main()
