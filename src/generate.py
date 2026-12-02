"""Draft a week of posts with Gemini (free tier). Drafts land in content/drafts for your review."""
import datetime
import json
import os
import random
import re
import time
from pathlib import Path

import yaml
from google import genai

from src.render import validate

ROOT = Path(__file__).resolve().parent.parent
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")  # check AI Studio for the current free model
FORMATS = ["carousel", "carousel", "single", "carousel"]

SCHEMAS = {
    "carousel": '{"type":"carousel","title":"","subtitle":"","slides":[{"heading":"","body":"","code":""}],"caption":"","hashtags":[]}',
    "single": '{"type":"single","title":"","points":[],"caption":"","hashtags":[]}',
}

PROMPT = """You write Instagram content for a SAP Basis administration page. Audience: junior to mid-level SAP Basis admins.
Topic: {topic}
Format: {fmt}

Return ONLY valid JSON in exactly this shape:
{schema}

Rules:
- Technical accuracy matters more than anything. Only name t-codes, commands and parameters you are certain exist. No invented details.
- Plain, human tone. Short sentences. No hype words, no emojis in slides.
- carousel: 5 to 7 slides. heading max 7 words. body max 200 characters. "code" is optional (a t-code or command, max 3 lines, 36 characters per line); use "" if none.
- single: a summary card. title max 8 words. 4 to 6 points, each max 70 characters.
- title is a hook that makes people want to swipe or save. subtitle max 60 characters.
- caption: first line is a hook, then 2-4 short lines, end with a question to invite comments. Max 500 characters.
- hashtags: exactly 5, relevant, lowercase, with #.
- No client names, no confidential data, no company logos.
"""


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50]


def main():
    topics = yaml.safe_load((ROOT / "topics.yaml").read_text(encoding="utf-8"))["topics"]
    used_path = ROOT / "content" / "used_topics.json"
    used = json.loads(used_path.read_text()) if used_path.exists() else []
    fresh = [t for t in topics if t not in used]
    if len(fresh) < len(FORMATS):
        used, fresh = [], topics[:]
    random.shuffle(fresh)

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    today = datetime.date.today().isoformat()
    out_dir = ROOT / "content" / "drafts"
    out_dir.mkdir(parents=True, exist_ok=True)

    for i, (fmt, topic) in enumerate(zip(FORMATS, fresh), 1):
        try:
            resp = client.models.generate_content(
                model=MODEL,
                contents=PROMPT.format(topic=topic, fmt=fmt, schema=SCHEMAS[fmt]),
                config={"response_mime_type": "application/json"})
            post = json.loads(resp.text)
            if fmt == "carousel":
                for s in post["slides"]:
                    if not s.get("code"):
                        s.pop("code", None)
            validate(post)
        except Exception as e:  # skip a bad draft, keep the rest
            print(f"Skipped '{topic}': {e}")
            continue
        path = out_dir / f"{today}-{i}-{slugify(post['title'])}.json"
        path.write_text(json.dumps(post, indent=2, ensure_ascii=False), encoding="utf-8")
        used.append(topic)
        print(f"Drafted: {path.name}")
        time.sleep(6)  # stay under free-tier rate limits

    used_path.write_text(json.dumps(used, indent=2))


if __name__ == "__main__":
    main()
