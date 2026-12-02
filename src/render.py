"""Render a post (carousel or single summary) into 1080x1350 JPEG slides."""
import argparse
import json
import os
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
W, H = CFG["size"]
C = CFG["colors"]
PAD = 80
MAXW = W - 2 * PAD
BOTTOM = H - 150  # content must stay above the footer

_BOLD = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf",
         "arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]
_REG = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf",
        "arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"]
_MONO = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "DejaVuSansMono.ttf",
         "consola.ttf", "/System/Library/Fonts/Menlo.ttc"]


def font(paths, size):
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def wrap(d, text, f, max_w):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split():
            trial = (cur + " " + word).strip()
            if d.textlength(trial, font=f) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def draw_text(d, text, f, x, y, max_w, fill, lh=1.3):
    for line in wrap(d, text, f, max_w):
        d.text((x, y), line, font=f, fill=fill)
        y += int(f.size * lh)
    return y


def draw_heading(d, text, y, max_h, start=84, lo=44):
    for size in range(start, lo - 1, -4):
        f = font(_BOLD, size)
        if len(wrap(d, text, f, MAXW)) * int(size * 1.2) <= max_h:
            break
    return draw_text(d, text, f, PAD, y, MAXW, C["text"], 1.2)


def canvas():
    img = Image.new("RGB", (W, H), C["bg"])
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 16], fill=C["accent"])
    d.text((PAD, 100), CFG["brand"].upper(), font=font(_BOLD, 32), fill=C["accent"])
    return img, d


def footer(d, n, total):
    f = font(_REG, 30)
    d.text((PAD, H - 100), CFG["handle"], font=f, fill=C["muted"])
    if total > 1:
        t = f"{n}/{total}"
        d.text((W - PAD - d.textlength(t, font=f), H - 100), t, font=f, fill=C["muted"])


def check_fit(y, label):
    if y > BOTTOM:
        raise ValueError(f"Text too long on {label} (ends at y={y}, limit {BOTTOM}). Shorten it.")


def code_box(d, code, y):
    f = font(_MONO, 36)
    lines = []
    for ln in code.split("\n"):
        lines += wrap(d, ln, f, MAXW - 80)
    h = len(lines) * 52 + 60
    d.rounded_rectangle([PAD, y, W - PAD, y + h], radius=24, fill=C["card"],
                        outline=C["accent"], width=3)
    ty = y + 30
    for ln in lines:
        d.text((PAD + 40, ty), ln, font=f, fill=C["accent"])
        ty += 52
    return y + h


def cover(p, n, total):
    img, d = canvas()
    y = draw_heading(d, p["title"], 380, 520)
    if p.get("subtitle"):
        draw_text(d, p["subtitle"], font(_REG, 40), PAD, y + 30, MAXW, C["muted"])
    d.text((PAD, H - 220), "Swipe  >", font=font(_BOLD, 40), fill=C["accent"])
    footer(d, n, total)
    return img


def content(s, idx, n, total):
    img, d = canvas()
    d.ellipse([PAD, 200, PAD + 96, 296], fill=C["accent"])
    d.text((PAD + 48, 248), str(idx), font=font(_BOLD, 52), fill=C["bg"], anchor="mm")
    y = draw_heading(d, s["heading"], 340, 260, start=72, lo=44)
    y = draw_text(d, s["body"], font(_REG, 44), PAD, y + 30, MAXW, C["text"], 1.4)
    if s.get("code"):
        y = code_box(d, s["code"], y + 40)
    check_fit(y, f"slide {n}")
    footer(d, n, total)
    return img


def cta(n, total):
    img, d = canvas()
    y = draw_heading(d, "Found this useful?", 420, 200, start=88)
    draw_text(d, CFG["cta"], font(_REG, 46), PAD, y + 30, MAXW, C["muted"], 1.4)
    footer(d, n, total)
    return img


def summary(p):
    img, d = canvas()
    y = draw_heading(d, p["title"], 220, 300, start=76, lo=48) + 50
    f = font(_REG, 40)
    for pt in p["points"]:
        d.ellipse([PAD, y + 16, PAD + 22, y + 38], fill=C["accent"])
        y = draw_text(d, pt, f, PAD + 54, y, MAXW - 54, C["text"], 1.35) + 30
    check_fit(y - 30, "summary post")
    footer(d, 1, 1)
    return img


def validate(p):
    if p.get("type") not in ("carousel", "single"):
        raise ValueError("type must be 'carousel' or 'single'")
    for k in ("title", "caption"):
        if not p.get(k):
            raise ValueError(f"missing '{k}'")
    if p["type"] == "carousel":
        if not 2 <= len(p.get("slides", [])) <= 8:
            raise ValueError("carousel needs 2-8 slides (cover + CTA bring it to max 10)")
        for s in p["slides"]:
            if not s.get("heading") or not s.get("body"):
                raise ValueError("each slide needs heading and body")
    elif not 2 <= len(p.get("points", [])) <= 6:
        raise ValueError("single post needs 2-6 points")


def render_post(p, out):
    validate(p)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if p["type"] == "single":
        imgs = [summary(p)]
    else:
        total = len(p["slides"]) + 2
        imgs = [cover(p, 1, total)]
        imgs += [content(s, i, i + 1, total) for i, s in enumerate(p["slides"], 1)]
        imgs.append(cta(total, total))
    paths = []
    for i, img in enumerate(imgs, 1):
        path = out / f"slide_{i}.jpg"
        img.save(path, "JPEG", quality=92)
        paths.append(path)
    return paths


def set_output(slug):
    line = f"slug={slug}\n"
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.write(line)
    else:
        print(line.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--next", action="store_true", help="render oldest post in content/queue")
    ap.add_argument("--file", help="render one JSON file (preview)")
    ap.add_argument("--out", default="preview")
    a = ap.parse_args()
    if a.next:
        files = sorted((ROOT / "content" / "queue").glob("*.json"))
        if not files:
            print("::warning::Queue is empty - nothing to post. Move reviewed drafts into content/queue.")
            set_output("")
            return
        f = files[0]
        render_post(json.loads(f.read_text(encoding="utf-8")), ROOT / "public" / f.stem)
        set_output(f.stem)
    elif a.file:
        paths = render_post(json.loads(Path(a.file).read_text(encoding="utf-8")), a.out)
        print("\n".join(map(str, paths)))
    else:
        ap.error("use --next or --file")


if __name__ == "__main__":
    main()
