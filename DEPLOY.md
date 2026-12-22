# Deploy — Mega Girl on a live Twilio number

Digital Ink — Terrell Sessions. Python 3.10+ standard library only.
One server process, one instance. Caller memory stands on disk at
`DATA_DIR`, so the host needs a **persistent disk/volume** mounted at
that path — on an ephemeral filesystem a restart or redeploy wipes
caller memory and the call-back moment dies with it. Keep the host
running through judging (February 4–16, 2027); judges dial the number.

## Env names (values in the host's env settings, never in git)

| Name | Value |
|---|---|
| `PORT` | Host-assigned port (default 8080) |
| `PUBLIC_WSS_URL` | `wss://YOUR-HOST/relay` — exact public host, `/relay` path |
| `TWILIO_ACCOUNT_SID` | From the Twilio Console (presence check only) |
| `TWILIO_AUTH_TOKEN` | From the Twilio Console — `/voice` verifies `X-Twilio-Signature` when set |
| `TWILIO_PHONE_NUMBER` | The number judges dial (display/docs) |
| `DATA_DIR` | Path on the persistent disk, e.g. `/data/caller-memory` |
| `VOICE_NAME` | Leave blank unless a named Twilio voice is chosen and tested |
| `LLM_API_URL` / `LLM_API_KEY` / `LLM_MODEL` | Leave blank for the local brain (no model cost, fastest replies). Set only after a live test — a slow model endpoint stalls the spoken turn |

## Deploy shapes in this repo

- `Dockerfile` — `docker build -t mega-girl . && docker run -p 8080:8080
  -v mega-girl-data:/data --env-file .env mega-girl`
  (`.env` on the host only, never committed; `.gitignore` covers it)
- `Procfile` — `web: python3 src/mega_girl_voice.py` for Procfile hosts
- Bare host: `PORT=8080 PUBLIC_WSS_URL=wss://YOUR-HOST/relay
  DATA_DIR=/data/caller-memory python3 src/mega_girl_voice.py`
  behind an HTTPS/WSS front (the host's TLS, or a reverse proxy that
  passes WebSocket upgrades and preserves the `Host` header — the
  signature check rebuilds the webhook URL from `Host`)

## Twilio Console wiring (after the account is upgraded)

1. Phone Numbers → buy a US local number with **Voice** capability.
2. On that number: Voice webhook = `https://YOUR-HOST/voice`, HTTP POST.
3. Call the number from a real phone. First call: name, "remember
   that …", "take a note: …", goodbye. Second call, same phone:
   welcome-back + recall. Third call, different phone: no welcome-back.
4. Check `https://YOUR-HOST/health` answers with Mega Girl stats.
5. Restart the server once and call again — memory must still stand
   (that is the persistent-disk proof).

## Live-call checks before the video

- Greeting heard once, clean, at answer — on the first call and on
  the welcome-back call. If she greets twice, stop and fix before
  recording (the TwiML `welcomeGreeting` and the server's setup reply
  both carry a greeting line; live audio decides).
- Barge-in: talk over her mid-reply; she stops and takes the new turn.
- Keypad 1 / 2 / 3 each answer.
- "Prove it" spoken proof lands clean in one turn.
- Goodbye ends the call.
