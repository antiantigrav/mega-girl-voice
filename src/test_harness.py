#!/usr/bin/env python3
"""Simulated-call harness — no Twilio account, no phone, stdlib only.

Starts the real server on a local port, fetches the TwiML a Twilio
number would fetch, then plays Conversation Relay calls over a real
WebSocket: setup / prompt / interrupt / dtmf frames in, text tokens
out. Proves turn flow, memory recall across calls, private-by-default
between callers, task work, and measures per-turn latency.

Run:  python3 src/test_harness.py
Writes harness-results.json next to this file's project root.
Exit 0 only if every check passes.
"""
import base64
import hashlib
import json
import os
import socket
import statistics
import struct
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import mega_girl_voice as mgv  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402

CHECKS = []
LATENCIES_MS = []


def check(name, ok, detail=""):
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


class WSClient:
    """Minimal RFC 6455 client (masked frames, as browsers/Twilio send)."""

    def __init__(self, port, path="/relay"):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        ).encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += self.sock.recv(4096)
        assert b"101" in resp.split(b"\r\n")[0], resp[:200]

    def send(self, obj):
        payload = json.dumps(obj).encode()
        mask = os.urandom(4)
        header = bytearray([0x81])
        if len(payload) < 126:
            header.append(0x80 | len(payload))
        else:
            header.append(0x80 | 126)
            header += struct.pack(">H", len(payload))
        masked = bytes(c ^ mask[i % 4] for i, c in enumerate(payload))
        self.sock.sendall(bytes(header) + mask + masked)

    def recv_turn(self, timeout=10):
        """Collect text tokens until last:true (or end). Returns dict."""
        self.sock.settimeout(timeout)
        tokens, ended = [], False
        started = time.perf_counter()
        first_ms = None
        while True:
            opcode, payload = mgv.ws_recv(self.sock)
            if opcode is None or opcode == 0x8:
                break
            if opcode == 0x9:
                mgv.ws_send_frame(self.sock, 0xA, payload)
                continue
            msg = json.loads(payload.decode())
            if msg.get("type") == "text":
                if first_ms is None:
                    first_ms = (time.perf_counter() - started) * 1000
                tokens.append(msg.get("token", ""))
                if msg.get("last"):
                    break
            elif msg.get("type") == "end":
                ended = True
                break
        total_ms = (time.perf_counter() - started) * 1000
        return {"text": "".join(tokens).strip(), "ended": ended,
                "first_token_ms": round(first_ms or total_ms, 3),
                "turn_ms": round(total_ms, 3)}

    def prompt(self, text):
        self.send({"type": "prompt", "voicePrompt": text,
                   "lang": "en-US", "last": True})
        turn = self.recv_turn()
        LATENCIES_MS.append(turn["turn_ms"])
        print(f"  caller: {text}\n  Mega Girl ({turn['turn_ms']} ms): "
              f"{turn['text']}")
        return turn

    def close(self):
        try:
            mgv.ws_send_frame(self.sock, 0x8)
            self.sock.close()
        except Exception:
            pass


def call(port, call_sid, number):
    ws = WSClient(port)
    ws.send({"type": "setup", "callSid": call_sid, "from": number,
             "to": "+10000000000", "customParameters": {}})
    greeting = ws.recv_turn()
    LATENCIES_MS.append(greeting["turn_ms"])
    print(f"  greeting ({greeting['turn_ms']} ms): {greeting['text']}")
    return ws, greeting


def main():
    started = time.perf_counter()
    tmp = tempfile.mkdtemp(prefix="mega-girl-memory-")
    mgv.Handler.agent = mgv.MegaGirl(data_dir=tmp)
    mgv.Handler.public_wss_url = "wss://example.invalid/relay"
    server = ThreadingHTTPServer(("127.0.0.1", 0), mgv.Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"server on 127.0.0.1:{port}, memory dir {tmp}")

    # TwiML the Twilio number's voice webhook returns.
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/voice",
        data=b"CallSid=CAtest&From=%2B15550001111&To=%2B15550002222")
    twiml = urllib.request.urlopen(req, timeout=5).read().decode()
    print(twiml)
    check("twiml_connect_conversation_relay",
          "<Connect>" in twiml and "<ConversationRelay" in twiml
          and 'url="wss://example.invalid/relay"' in twiml)
    check("twiml_welcome_greeting", "welcomeGreeting=" in twiml
          and "Mega Girl" in twiml)
    health = json.loads(urllib.request.urlopen(
        f"http://127.0.0.1:{port}/health", timeout=5).read())
    check("health_endpoint", health["agent"] == "Mega Girl")

    # Signature check unit proof (no real token used).
    sig_ok = mgv.check_twilio_signature(
        "test-token", "https://example.invalid/voice", {"From": "+1"},
        __import__("hmac").new(
            b"test-token", b"https://example.invalid/voiceFrom+1",
            hashlib.sha1).digest() and base64.b64encode(
            __import__("hmac").new(
                b"test-token", b"https://example.invalid/voiceFrom+1",
                hashlib.sha1).digest()).decode())
    check("twilio_signature_check", sig_ok)

    print("\nCALL 1 — first-time caller")
    ws, greet = call(port, "CA-call-1", "+15550001111")
    check("greeting_names_mega_girl", "Mega Girl" in greet["text"])
    t = ws.prompt("My name is Terrell")
    check("name_saved", "Terrell" in t["text"])
    t = ws.prompt("Remember that my favorite project is the Infinite Hard Drive")
    check("fact_remembered_private", "Locked in" in t["text"]
          and "private" in t["text"])
    t = ws.prompt("Take a note: call the studio about the demo video")
    check("task_saved", "Task saved" in t["text"])
    ws.send({"type": "interrupt",
             "utteranceUntilInterrupt": "Locked in",
             "durationUntilInterruptMs": 400})
    t = ws.prompt("Sorry, go ahead — who are you?")
    check("interrupt_then_turn", "Mega Girl" in t["text"]
          and "Digital Ink" in t["text"])
    ws.send({"type": "dtmf", "digit": "2"})
    t = ws.recv_turn()
    print(f"  dtmf 2 -> {t['text']}")
    check("dtmf_recall", "remember" in t["text"].lower())
    t = ws.prompt("Prove it — how do you remember?")
    check("seed_proof_spoken", "seed form" in t["text"]
          and "g/" in t["text"] and "all verified" in t["text"]
          and "Infinite Hard Drive" in t["text"], t["text"][:200])
    t = ws.prompt("Goodbye")
    check("goodbye_ends_session", t["ended"] or "Bye" in t["text"])
    ws.close()

    print("\nCALL 2 — same caller, new call: memory across calls")
    ws, greet = call(port, "CA-call-2", "+15550001111")
    check("welcome_back_recognizes_caller", "Welcome back" in greet["text"])
    t = ws.prompt("What do you remember about my favorite project?")
    check("recall_across_calls",
          "infinite hard drive" in t["text"].lower()
          and "pin verified" in t["text"], t["text"][:160])
    t = ws.prompt("What are my tasks?")
    check("task_recalled_across_calls", "studio" in t["text"])
    ws.close()

    print("\nCALL 3 — different caller: private by default")
    ws, greet = call(port, "CA-call-3", "+15559998888")
    check("new_caller_not_welcomed_back",
          "Welcome back" not in greet["text"])
    t = ws.prompt("What do you remember about the Infinite Hard Drive project?")
    check("private_memory_not_shared",
          "favorite project is the Infinite" not in t["text"], t["text"][:160])
    ws.close()

    # Persistence: a fresh agent over the same seed folder remembers.
    agent2 = mgv.MegaGirl(data_dir=tmp)
    hits = agent2.cortex.recall(
        "favorite project Infinite Hard Drive",
        agent=mgv.caller_key("+15550001111"))
    check("seed_memory_persists_on_disk",
          bool(hits) and hits[0]["pin_verified"])
    verify = agent2.cortex.verify_all()
    check("all_seed_pins_verify", verify["ok"],
          f"{verify['memories']} memories, {verify['pieces_checked']} pieces")
    raw = Path(tmp, "index.json").read_text()
    check("raw_phone_number_never_stored", "5550001111" not in raw)

    server.shutdown()
    elapsed = time.perf_counter() - started
    lat = sorted(LATENCIES_MS)
    results = {
        "method": "local simulated Conversation Relay calls over real "
                  "WebSocket to the real server; latency = prompt sent "
                  "to final text token received, perf_counter",
        "checks": CHECKS,
        "passed": sum(c["ok"] for c in CHECKS), "total": len(CHECKS),
        "turns_measured": len(lat),
        "latency_ms": {
            "min": lat[0], "median": round(statistics.median(lat), 3),
            "mean": round(statistics.mean(lat), 3), "max": lat[-1],
            "all": lat},
        "harness_elapsed_s": round(elapsed, 3),
        "cortex_stats": agent2.cortex.stats(),
        "verify_all": verify,
    }
    out = Path(__file__).resolve().parent.parent / "harness-results.json"
    out.write_text(json.dumps(results, indent=2))
    print(f"\n{results['passed']}/{results['total']} checks passed; "
          f"turn latency median {results['latency_ms']['median']} ms, "
          f"max {lat[-1]} ms over {len(lat)} turns; "
          f"harness {elapsed:.3f} s")
    print(f"results: {out}")
    return 0 if results["passed"] == results["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
