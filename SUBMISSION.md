# Devpost submission — Twilio Voice AI Hackathon (paste-ready)

**Project name:** Mega Girl — the voice agent who remembers you
**Track:** Track 2: The Voice-First NPC
**Entrant:** Terrell Sessions / Digital Ink (solo)
**Deadline:** January 25, 2027, 5:00 PM PT / 8:00 PM ET

Fill the three `[ADD AT SUBMISSION]` fields, then paste each section into
its Devpost field. Nothing else in this text needs changing.

---

## Tagline

Other voice agents forget you when you hang up. Mega Girl doesn't.

## What it does

Mega Girl is a voice-first character who lives on a phone number — and she
remembers the people who call her.

Call her and she introduces herself. Tell her your name. Tell her
"remember that my favorite project is the Infinite Hard Drive." Give her
work: "take a note — call the studio about the demo video." Interrupt her
mid-sentence; she stops and listens. Press 2 and she reads back what she
remembers about you. Then hang up.

Call back from the same number and she knows you: "Welcome back. I
remember you." Ask "what do you remember about my favorite project?" and
she answers with the fact, when you told her, and that the memory's pin
verified before she spoke it. Ask for your tasks and she reads them back.
Call from a different number and you are a stranger — a caller's memories
are private by default and are never shared with another caller.

Say "prove it" on the call (or press 3) and she proves it live: how many
memories, how many seed pieces, your memory's g address and whole pin, and
every pin re-checked at its location while you listen.

That memory is Cortex Seed Memory, my Infinite Hard Drive seed format:
every memory is cut into 524,288-byte seed pieces standing at computed
g/<x>/<y>/<z> addresses, with a sha256 pin on every piece and on the
whole. Recall reads each piece back from its address and checks the pin at
that location before any text is returned, ranks by relevance, and carries
provenance — who told her, when, pin verified. Every turn also leaves a
decision trace: what she heard, what she did, and the measured reply time.

Who is it for? Anyone who has repeated themselves to a voice agent that
forgot them. A character people call back because she actually knows them
— and the same memory layer turns a hotline into an agent that keeps your
notes and tasks between calls.

## How it uses Twilio

Twilio Conversation Relay carries the live call: Twilio handles speech
recognition, text-to-speech, turn-taking and interruptions on a real phone
number. My server (Python standard library only, WebSocket implemented in
the repo) returns TwiML from `POST /voice` —
`<Connect><ConversationRelay url="wss://…/relay" welcomeGreeting="…"
interruptible="any" dtmfDetection="true"/></Connect>` — then exchanges JSON
messages with Twilio over the WebSocket: `setup` (callSid, caller number),
`prompt` (transcribed speech), `interrupt`, and `dtmf` in; streamed `text`
tokens with `last: true` ending each turn, and `end` on goodbye, out.
The `/voice` webhook verifies `X-Twilio-Signature` when the auth token is
configured. Bring your own LLM: set `LLM_API_URL` / `LLM_API_KEY` /
`LLM_MODEL` for any OpenAI-compatible chat endpoint and replies are
generated grounded in the recalled memories; with no keys set, her local
brain answers, so she works and is testable offline.

## How we built it

Solo build by Terrell Sessions / Digital Ink. New for this hackathon: the
Conversation Relay server, Mega Girl's character and call logic,
per-caller private memory keying (hash of the caller number — the raw
number is never stored), decision traces, task/note work on the call, and
a simulated-call harness that plays full Conversation Relay calls over a
real WebSocket with no Twilio account. Reused from my own earlier work:
Cortex Seed Memory (`cortex_seed.py`, MIT), the seed-form memory layer
under her.

## Measured results (local harness, in the repo)

`python3 src/test_harness.py`, run Dec 21, 2026 — 20/20 checks passed:
TwiML shape, signature check, greeting, name/fact/task saved, interrupt
handling, DTMF recall, seed proof spoken, goodbye ending the session,
welcome-back recognition, recall across calls with provenance and pin
verified, tasks read back, a different caller getting none of it, seed
persistence on disk, all pins verified, raw phone number never stored.
Server-side turn latency over 12 measured turns (prompt sent to final text
token, loopback): median 1.149 ms, mean 1.187 ms, max 2.805 ms. Twilio
speech time on a live call is not in those numbers. Full record:
`harness-results.json`.

## Testing access

- Phone number judges can dial: `[ADD AT SUBMISSION — Twilio number]`
- Code repository (public, MIT license at top): `[ADD AT SUBMISSION — repo URL]`
- Demo video (public YouTube, under 3 minutes): `[ADD AT SUBMISSION — video URL]`
- No login needed to call. Say "my name is …", "remember that …",
  "take a note: …", hang up, call back, ask "what do you remember
  about me?" Say "prove it" or press 3 for the seed proof. Press 2 for
  read-back, 1 to give her something to remember.

## Architecture (optional write-up)

Caller → Twilio number → voice webhook `POST /voice` returns TwiML
`<Connect><ConversationRelay>` → Twilio opens `wss://…/relay` and streams
`setup`/`prompt`/`interrupt`/`dtmf` JSON → Mega Girl recalls this caller's
private seed memories (pin-verified at their g addresses, relevance-ranked,
with provenance) → local brain or configured LLM replies grounded in that
memory → `text` tokens stream back sentence by sentence → Twilio speaks
them. New facts, tasks, and a decision trace for the turn are written back
into Cortex Seed Memory and saved to disk in seed form.

## Built for Twilio — judging map

Twilio's line for this hackathon: **build AI agents people actually
want to talk to**. Mega Girl is built to that line — a voice-first
character who remembers you, in Digital Ink seed form:

- **Technological Implementation** — a real-time, interactive voice
  agent on Twilio Conversation Relay, with turn-taking, keypad paths,
  interruption-aware replies, measured reply time on every turn, and
  a deterministic local brain that runs with no keys, plus an optional
  model endpoint grounded in recalled memory.
- **Design** — the call feels natural to a real caller: she greets,
  remembers what you told her on an earlier call, takes notes, reads
  tasks back, and handles the unknown plainly instead of inventing.
- **Potential Impact** — a memorable experience people want to call
  back, because the memory is real: private by default, keyed to a
  hash of the caller number, the raw number never written into a
  memory.
- **Innovation/Idea** — beyond a support bot: say "prove it" and she
  states her seed form live on the call — memories, pieces, your
  g/<x>/<y>/<z> address, whole pin — and re-checks every pin at its
  location on the spot. That memory is Cortex Seed Memory, Terrell
  Sessions' Infinite Hard Drive format: 524,288 B pieces, sha256 pin
  per piece and per whole.
- **Presentation** — the demo opens on a live call working end to end,
  then shows what Twilio powers and what the seed memory proves.
