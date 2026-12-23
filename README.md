# Mega Girl — the voice agent who remembers you

**Digital Ink — Terrell Sessions**

Twilio Voice AI Hackathon (Devpost) entry. **Track 2: The Voice-First NPC.**
Deadline: January 25, 2027, 5:00 PM PT / 8:00 PM ET.
Official page: https://twilio.devpost.com/ — rules: https://twilio.devpost.com/rules

> Other voice agents forget you when you hang up. Mega Girl doesn't.

Mega Girl is a character who comes to life on a live phone call — and she
remembers the people who call her. Tell her your name, tell her something
worth keeping, give her a task. Hang up. Call back days later from the same
number and she greets you as a returning caller, recalls what you told her,
says when you told her, and confirms the memory's pin verified before she
speaks it. A different caller gets none of it: caller memories are private
by default.

**Judges — call her:** `[PHONE NUMBER — added at submission]`
No login needed. Say "my name is …", "remember that …", "take a note: …",
hang up, call back from the same phone, ask "what do you remember about
me?" Then say "prove it", or press 3.

## How it works

```
Caller ──phone──▶ Twilio number ──TwiML──▶ POST /voice
                                              │ <Connect><ConversationRelay>
                                              ▼
                                    wss://…/relay  (this server)
                                    setup / prompt / interrupt / dtmf
                                              │ text tokens back
                                              ▼
                                    Mega Girl (character + local brain,
                                    optional bring-your-own LLM)
                                              │
                                              ▼
                                    Cortex Seed Memory
                                    seed pieces at g/<x>/<y>/<z>,
                                    sha256 pin per piece and per whole
```

- **Twilio Conversation Relay** handles the call, speech recognition,
  text-to-speech, turn-taking and interruptions. This server exchanges JSON
  text messages with Twilio over a WebSocket: `setup`, `prompt`,
  `interrupt`, `dtmf`, `error` in; `text` tokens (streamed sentence by
  sentence, `last: true` ends the turn) and `end` out.
- **Cortex Seed Memory** (`src/cortex_seed.py`) is Terrell Sessions'
  Infinite Hard Drive seed format: data cut into 524,288 B pieces, every
  piece at a computed `g/<x>/<y>/<z>` address, a sha256 pin on every piece
  and on the whole, location checked by location before any text is
  returned. Recall is relevance-scored and carries provenance — who told
  her, when, pin verified or not.
- **Private by default.** A caller's memories are stored `shared=False`,
  keyed to a hash of the caller number. The raw number is never written
  into a memory or the index (harness-checked). Shared memory holds only
  who Mega Girl is.
- **Seed proof, spoken on the call.** Say "prove it" (or press 3) and she
  states her seed form live: memories, pieces, the caller's g address and
  whole pin, and re-checks every pin at its location on the spot —
  "That's not a database row. That's the Infinite Hard Drive."
- **Decision traces.** Every turn records what she heard, what she did,
  and the measured reply time, as a private seed memory.
- **Real work on the call.** "Take a note / remind me to …" saves a task;
  "What are my tasks?" reads them back on a later call. Pressing 2 on the
  keypad reads back what she remembers about you; pressing 1 prompts for
  something to remember.
- **Brain.** A deterministic local brain runs with no keys at all, so the
  agent works and is testable offline. Set `LLM_API_URL` / `LLM_API_KEY` /
  `LLM_MODEL` (OpenAI-compatible chat endpoint) and replies come from that
  model, grounded in the recalled memories, with the local brain as
  fallback on any error.

Python standard library only — the WebSocket server is implemented in
`src/mega_girl_voice.py` (RFC 6455). No packages to install.

## Run it

```bash
python3 src/test_harness.py     # simulated calls, no Twilio account needed
PORT=8080 PUBLIC_WSS_URL=wss://YOUR-HOST/relay python3 src/mega_girl_voice.py
```

Deploy steps, env names, and the persistent-disk requirement for caller
memory: `DEPLOY.md`. Names only in `.env.example`; values live in the
host's env settings, never in code or git.

## Measured proof (local harness, Dec 21, 2026)

`src/test_harness.py` starts the real server, fetches the TwiML, and plays
three Conversation Relay calls over a real WebSocket: a first call (name,
fact, task, interrupt, DTMF, goodbye), a second call from the same number
(welcome-back greeting, recall across calls with provenance, tasks read
back), and a call from a different number (no welcome-back, private memory
not shared). It also checks seed persistence on disk, all pins verifying,
and the raw phone number never being stored.

Measured Dec 21, 2026 (method: prompt sent to final text token received,
`perf_counter`, local loopback; record in `harness-results.json`):

- **20/20 checks passed**
- Turn latency over 12 measured turns: **median 1.149 ms, mean 1.187 ms,
  min 0.296 ms, max 2.805 ms** (server-side reply time only — Twilio
  speech recognition / text-to-speech time on a live call is not in these
  numbers)
- Harness elapsed: 0.556 s; 15 seed memories, 15 pieces, all pins verified

Re-run `python3 src/test_harness.py` to reproduce; numbers will vary by
machine.

## Files

- `src/mega_girl_voice.py` — Conversation Relay server, TwiML endpoint,
  Mega Girl character/work/memory logic
- `src/cortex_seed.py` — Cortex Seed Memory (Terrell Sessions, MIT)
- `src/test_harness.py` — simulated-call harness, measured results
- `harness-results.json` — recorded harness run, Dec 21, 2026
- `SUBMISSION.md` — Devpost submission text, ready to paste
- `VIDEO-SCRIPT.md` — under-3-minute live-call demo script
- `ARCHITECTURE.md` — call flow and turn flow
- `DEPLOY.md` — deploy-ready steps and env names
- `Dockerfile`, `Procfile` — one-command deploy shapes
- `tools/seed_pack.py` — seed-pack / expand with run-back gate
- `LICENSE` — MIT, Terrell Sessions / Digital Ink

## New work statement

Mega Girl's voice agent, the Conversation Relay server, the harness, and
the caller-memory layer were built new for this hackathon after December 1,
2026. Cortex Seed Memory (`src/cortex_seed.py`) is Terrell Sessions' own
earlier work, reused as the memory layer under her; the voice character,
call handling, privacy keying, decision traces, and task work on top of it
are the new build.


## Agensi

Digital Ink — Terrell Sessions, exclusive rights.

6 skills, $9.99 one-time:

- [Mega Girl — The Voice Agent Who Remembers You](https://www.agensi.io/skills/mega-girl-the-voice-agent-who-remembers-you)
- [Cortex Seed Memory](https://www.agensi.io/skills/cortex-seed-memory)
- [Infinite Hard Drive](https://www.agensi.io/skills/infinite-hard-drive)
- [Cortex Team Memory for Jira, Confluence, and Rovo](https://www.agensi.io/skills/cortex-team-memory-for-jira-confluence-and-rovo)
- [Cortex Draft Coach](https://www.agensi.io/skills/cortex-draft-coach)
- [Ink Aria Spark Agents](https://www.agensi.io/skills/ink-aria-spark-agents)
