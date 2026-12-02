# SAP Basis Instagram autoposter (free)

Flow: topics.yaml -> Gemini drafts (Sunday) -> you review -> content/queue -> GitHub Actions renders slides,
pushes them to the repo, Instagram API fetches them and publishes (Mon/Wed/Fri 10:00 IST).

## Weekly routine (5 min)
1. Open content/drafts, fix any technical errors, edit captions.
2. Move good ones into content/queue (oldest filename posts first; prefix 001-, 002-... to control order).
3. Delete the rest.

## Preview locally
pip install -r requirements.txt
python -m src.render --file content/queue/001-daily-health-check.json --out preview

## Secrets (repo Settings > Secrets and variables > Actions)
IG_ACCESS_TOKEN, IG_USER_ID, GEMINI_API_KEY, GH_PAT (fine-grained PAT, this repo, "Secrets: read and write")

## Post format (JSON)
carousel: type, title, subtitle, slides[{heading, body, code?}] (2-8), caption, hashtags
single:   type, title, points[] (2-6), caption, hashtags
