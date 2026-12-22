# Architecture — Mega Girl voice agent

**Digital Ink — Terrell Sessions** · Twilio Voice AI Hackathon, Track 2

```
Caller (any phone)
   │  live phone call
   ▼
Twilio phone number ── voice webhook POST /voice ──▶ this server
   │                                                    │ TwiML:
   │                                                    │ <Connect><ConversationRelay
   │                                                    │   url="wss://HOST/relay"
   │                                                    │   welcomeGreeting="Hey, it's Mega Girl…"
   │                                                    │   interruptible="any" dtmfDetection="true"/>
   │  Twilio Conversation Relay: speech recognition,    │
   │  text-to-speech, turn-taking, interruptions        │
   ▼                                                    ▼
WebSocket wss://HOST/relay  ◀── JSON messages ──▶  Mega Girl server
   setup {callSid, from, to}                         (Python stdlib only,
   prompt {voicePrompt, last}                         RFC 6455 in-repo)
   interrupt {utteranceUntilInterrupt}                     │
   dtmf {digit}                                            ▼
   text {token, last}  ── streamed sentence by sentence   Character + work:
   end {handoffData}                                      name / remember /
                                                          task / recall /
                                                          seed proof / goodbye
                                                               │
                                          optional LLM ◀───────┤  LLM_API_URL/KEY/MODEL
                                          (grounded in recall, │  local brain fallback
                                           fallback local)     ▼
                                                    Cortex Seed Memory
                                                    seed pieces 524,288 B
                                                    g/<x>/<y>/<z> addresses
                                                    sha256 pin per piece
                                                    + per whole, checked
                                                    at location on recall
                                                    private per caller
                                                    (hash of number),
                                                    provenance, decision
                                                    traces, saved to disk
                                                    in seed form (DATA_DIR)
```

Turn flow: Twilio transcribes → `prompt` → Mega Girl recalls this caller's
private seed memories (pin-verified, relevance-ranked) → reply generated
(local brain, or configured LLM grounded in recall) → `text` tokens stream
back, `last: true` ends the turn → Twilio speaks. Interruptions arrive as
`interrupt`; the next prompt is answered fresh. Keypad: 1 = tell me
something to remember, 2 = read back what I remember about you,
3 = seed proof spoken live. Goodbye sends `end`.

Security: `/voice` verifies `X-Twilio-Signature` when `TWILIO_AUTH_TOKEN`
is set. Caller memories keyed to a hash of the number; raw number never
stored. Credentials live only in host env vars (`.env.example` names only).
