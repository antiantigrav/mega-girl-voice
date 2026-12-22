#!/usr/bin/env python3
"""
Cortex seed memory store.

Terrell's seed format is his Infinite Hard Drive format: data cut into
524,288 B pieces, each piece at a computed g/<x>/<y>/<z> address
(x = n % 256, y = (n // 256) % 256, z = n // 65536), a sha256 pin per
piece and a sha256 pin per whole, location checked by location.

A memory is stored as seed pieces. Recall reads each piece back from its
address, checks the piece pin at that location, checks the whole pin,
and only then returns the text, with provenance: who learned it, when,
and whether the pin verified.

Python standard library only.
"""

import hashlib
import json
import re
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

PIECE_SIZE = 524_288  # bytes per seed piece


def address_for(n):
    """Computed seed address for piece number n: g/<x>/<y>/<z>."""
    x = n % 256
    y = (n // 256) % 256
    z = n // 65536
    return f"g/{x}/{y}/{z}"


def _pin(data):
    return hashlib.sha256(data).hexdigest()


def _words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


class CortexSeedMemory:
    """Seed-form memory shared across agents.

    remember() cuts text bytes into seed pieces and stores the pieces.
    recall() is location-checked: every piece pin is verified at its
    address before any text is returned.

    Sharing: a memory with shared=True can be recalled by any agent.
    A memory with shared=False can be recalled only by the agent that
    learned it. recall(agent=None) searches shared memories.
    promote() moves a private memory to shared and records when.

    Learning loop: recall() records each returned memory's use
    (use_count, last_used) and ranking adds a small bonus for
    memories that proved useful. learn_from_outcome() records
    whether a recalled memory worked and strengthens or weakens
    its ranking from then on.
    """

    def __init__(self):
        self._records = {}   # memory id -> record dict
        self._pieces = {}    # address -> piece bytes
        self._next_piece = 0  # global piece counter; drives g/x/y/z

    # -- write ---------------------------------------------------------

    def remember(self, agent, text, kind="memory", shared=True):
        """Cut text into seed form, store the pieces, return the record.

        The record carries the id, the whole pin, and per piece: number,
        address, pin, and size.
        """
        data = text.encode("utf-8")
        whole_pin = _pin(data)

        pieces = []
        # An empty text still gets one zero-byte piece, so its location
        # and pins stand the same way as any other memory.
        chunks = [data[i:i + PIECE_SIZE]
                  for i in range(0, len(data), PIECE_SIZE)] or [b""]
        for chunk in chunks:
            n = self._next_piece
            self._next_piece += 1
            address = address_for(n)
            self._pieces[address] = chunk
            pieces.append({
                "n": n,
                "address": address,
                "pin": _pin(chunk),
                "size": len(chunk),
            })

        record = {
            "id": uuid.uuid4().hex,
            "agent": agent,
            "kind": kind,
            "shared": bool(shared),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "promoted_at": None,
            "promoted_by": None,
            "use_count": 0,
            "last_used": None,
            "success_count": 0,
            "failure_count": 0,
            "outcome_score": 0,
            "last_outcome_at": None,
            "last_outcome_worked": None,
            "bytes": len(data),
            "words": len(_words(text)),
            "whole_pin": whole_pin,
            "pieces": pieces,
        }
        self._records[record["id"]] = record
        return self._copy(record)

    # -- promote / learning loop ----------------------------------------

    @staticmethod
    def _ensure_fields(record):
        """Fill promotion and learning fields on older records."""
        record.setdefault("promoted_at", None)
        record.setdefault("promoted_by", None)
        record.setdefault("use_count", 0)
        record.setdefault("last_used", None)
        record.setdefault("success_count", 0)
        record.setdefault("failure_count", 0)
        record.setdefault("outcome_score", 0)
        record.setdefault("last_outcome_at", None)
        record.setdefault("last_outcome_worked", None)
        return record

    def promote(self, memory_id, agent=None):
        """Move one private memory to shared. Returns the record copy.

        The move is recorded: promoted_at carries when it happened
        and promoted_by carries who moved it (the agent that learned
        the memory, when no agent is named). The pieces, addresses,
        and pins do not move. Returns None when no such memory
        stands. Promoting a memory that already stands shared
        returns it as it stands, promoted_at untouched.
        """
        record = self._records.get(memory_id)
        if record is None:
            return None
        self._ensure_fields(record)
        if not record["shared"]:
            record["shared"] = True
            record["promoted_at"] = datetime.now(timezone.utc).isoformat()
            record["promoted_by"] = agent if agent is not None \
                else record["agent"]
        return self._copy(record)

    def learn_from_outcome(self, memory_id, worked):
        """Record whether a recalled memory worked. Returns the copy.

        worked=True strengthens the memory's ranking from then on;
        worked=False weakens it. The outcome is recorded on the
        memory: success_count, failure_count, outcome_score,
        last_outcome_at, and last_outcome_worked. Returns None when
        no such memory stands.
        """
        record = self._records.get(memory_id)
        if record is None:
            return None
        self._ensure_fields(record)
        if worked:
            record["success_count"] += 1
            record["outcome_score"] += 1
        else:
            record["failure_count"] += 1
            record["outcome_score"] -= 1
        record["last_outcome_at"] = datetime.now(timezone.utc).isoformat()
        record["last_outcome_worked"] = bool(worked)
        return self._copy(record)

    # -- read ----------------------------------------------------------

    def _read_verified(self, record):
        """Read pieces at their addresses and check every pin.

        Returns (text, True) when each piece pin matches at its location
        and the reassembled bytes match the whole pin; (None, False)
        otherwise.
        """
        chunks = []
        for piece in record["pieces"]:
            data = self._pieces.get(piece["address"])
            if data is None or _pin(data) != piece["pin"]:
                return None, False
            if len(data) != piece["size"]:
                return None, False
            chunks.append(data)
        whole = b"".join(chunks)
        if _pin(whole) != record["whole_pin"]:
            return None, False
        return whole.decode("utf-8"), True

    def recall(self, query, agent=None, limit=5):
        """Location-checked recall, scored by word overlap.

        Each candidate memory is read back piece by piece from its
        addresses and every pin is verified before the text is scored
        or returned. Matches carry provenance: who learned it, when,
        kind, shared, whole pin, piece addresses, and pin_verified.

        Ranking: score is the word-overlap share, plus a small use
        bonus for uses that proved useful (0.01 per worked outcome,
        capped at 0.10) and an outcome bonus (0.04 per net worked
        outcome, capped at +/-0.20), so a memory that proved useful
        ranks ahead of an equal match and one that failed falls
        behind. Every memory this recall returns has its use
        recorded: use_count goes up by one and last_used is stamped.
        A memory merely recalled often earns no bonus on that alone;
        the bonus is earned when learn_from_outcome() records that
        the recall worked.
        """
        query_words = set(_words(query))
        if not query_words:
            return []

        matches = []
        for record in self._records.values():
            if agent is None:
                if not record["shared"]:
                    continue
            elif not record["shared"] and record["agent"] != agent:
                continue

            text, verified = self._read_verified(record)
            if not verified:
                continue

            overlap = query_words & set(_words(text))
            if not overlap:
                continue
            self._ensure_fields(record)
            base_score = len(overlap) / len(query_words)
            use_bonus = min(record["success_count"], 10) * 0.01
            outcome_bonus = max(-0.20, min(0.20,
                                           record["outcome_score"] * 0.04))
            score = base_score + use_bonus + outcome_bonus

            matches.append({
                "id": record["id"],
                "text": text,
                "score": round(score, 4),
                "base_score": round(base_score, 4),
                "use_bonus": round(use_bonus, 4),
                "outcome_bonus": round(outcome_bonus, 4),
                "matched_words": sorted(overlap),
                "agent": record["agent"],
                "kind": record["kind"],
                "shared": record["shared"],
                "created_at": record["created_at"],
                "promoted_at": record["promoted_at"],
                "promoted_by": record["promoted_by"],
                "use_count": record["use_count"],
                "last_used": record["last_used"],
                "success_count": record["success_count"],
                "failure_count": record["failure_count"],
                "outcome_score": record["outcome_score"],
                "whole_pin": record["whole_pin"],
                "addresses": [p["address"] for p in record["pieces"]],
                "pin_verified": verified,
            })

        matches.sort(key=lambda m: (-m["score"], m["created_at"]))
        returned = matches[:limit]

        # Learning loop: record the use of every memory handed back.
        used_at = datetime.now(timezone.utc).isoformat()
        for match in returned:
            record = self._records[match["id"]]
            record["use_count"] += 1
            record["last_used"] = used_at
            match["use_count"] = record["use_count"]
            match["last_used"] = used_at
        return returned

    # -- forget / verify / stats ---------------------------------------

    def forget(self, memory_id):
        """Remove one memory and its pieces. Returns True if it stood."""
        record = self._records.pop(memory_id, None)
        if record is None:
            return False
        for piece in record["pieces"]:
            self._pieces.pop(piece["address"], None)
        return True

    def verify_all(self):
        """Check every piece pin at its address and every whole pin."""
        failures = []
        pieces_checked = 0
        for record in self._records.values():
            for piece in record["pieces"]:
                pieces_checked += 1
                data = self._pieces.get(piece["address"])
                if data is None:
                    failures.append({
                        "id": record["id"],
                        "address": piece["address"],
                        "problem": "piece missing at address",
                    })
                elif _pin(data) != piece["pin"]:
                    failures.append({
                        "id": record["id"],
                        "address": piece["address"],
                        "problem": "piece pin mismatch at address",
                    })
            _, verified = self._read_verified(record)
            if not verified and not any(
                    f["id"] == record["id"] for f in failures):
                failures.append({
                    "id": record["id"],
                    "address": None,
                    "problem": "whole pin mismatch",
                })
        return {
            "memories": len(self._records),
            "pieces_checked": pieces_checked,
            "ok": not failures,
            "failures": failures,
        }

    def stats(self):
        """Counts for the store.

        Tokens estimate method: words * 1.33 approx, words counted as
        alphanumeric runs in the remembered text.
        """
        words = sum(r["words"] for r in self._records.values())
        return {
            "memories": len(self._records),
            "promoted": sum(1 for r in self._records.values()
                            if self._ensure_fields(r)["promoted_at"]),
            "total_uses": sum(self._ensure_fields(r)["use_count"]
                              for r in self._records.values()),
            "pieces": len(self._pieces),
            "bytes": sum(r["bytes"] for r in self._records.values()),
            "words": words,
            "tokens_estimate": round(words * 1.33),
            "tokens_method": "words * 1.33 approx",
            "piece_size": PIECE_SIZE,
        }

    # -- save / load -----------------------------------------------------

    def save(self, folder):
        """Save the JSON index and the pieces to a folder.

        Pieces stand as files at their addresses under the folder:
        <folder>/g/<x>/<y>/<z>. The index stands at <folder>/index.json.
        Returns the folder path.
        """
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        for address, data in self._pieces.items():
            path = folder / address
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        index = {
            "piece_size": PIECE_SIZE,
            "next_piece": self._next_piece,
            "records": list(self._records.values()),
        }
        (folder / "index.json").write_text(
            json.dumps(index, indent=2), encoding="utf-8")
        return str(folder)

    @classmethod
    def load(cls, folder):
        """Load a store saved by save(): index.json plus piece files
        read back from their g/<x>/<y>/<z> addresses."""
        folder = Path(folder)
        index = json.loads((folder / "index.json").read_text(
            encoding="utf-8"))
        store = cls()
        store._next_piece = index["next_piece"]
        for record in index["records"]:
            store._records[record["id"]] = cls._ensure_fields(record)
            for piece in record["pieces"]:
                path = folder / piece["address"]
                store._pieces[piece["address"]] = path.read_bytes()
        return store

    @staticmethod
    def _copy(record):
        return json.loads(json.dumps(record))


def _demo():
    started = time.perf_counter()
    cortex = CortexSeedMemory()

    r1 = cortex.remember(
        "agent-a",
        "Terrell's seed format cuts data into 524288 byte pieces at "
        "computed g x y z addresses with a sha256 pin per piece.",
        kind="fact", shared=True)
    r2 = cortex.remember(
        "agent-b",
        "Recall checks the pin at the location before returning text, "
        "so a memory stands by its address and its pin.",
        kind="fact", shared=True)
    r3 = cortex.remember(
        "agent-a",
        "Private note for agent-a only: the launch checklist draft.",
        kind="note", shared=False)
    # One memory larger than a single piece, to show the cut.
    big = cortex.remember(
        "agent-b", "seed " * 120_000, kind="bulk", shared=True)

    print("remembered:")
    for record in (r1, r2, r3, big):
        print(f"  id={record['id'][:8]} agent={record['agent']} "
              f"kind={record['kind']} shared={record['shared']} "
              f"bytes={record['bytes']} pieces={len(record['pieces'])} "
              f"addresses={[p['address'] for p in record['pieces']]} "
              f"whole_pin={record['whole_pin'][:16]}...")

    print("\nrecall 'seed pieces pin address' as agent-b:")
    for match in cortex.recall("seed pieces pin address", agent="agent-b"):
        print(f"  score={match['score']} from={match['agent']} "
              f"when={match['created_at']} "
              f"pin_verified={match['pin_verified']} "
              f"text={match['text'][:80]!r}")

    print("\nrecall 'launch checklist' as agent-b (private to agent-a):")
    print(f"  matches={len(cortex.recall('launch checklist', agent='agent-b'))}")
    print("recall 'launch checklist' as agent-a:")
    print(f"  matches={len(cortex.recall('launch checklist', agent='agent-a'))}")

    promoted = cortex.promote(r3["id"])
    print(f"\npromote r3: shared={promoted['shared']} "
          f"promoted_at={promoted['promoted_at']} "
          f"promoted_by={promoted['promoted_by']}")
    hits = cortex.recall("launch checklist", agent="agent-b")
    print(f"recall 'launch checklist' as agent-b after promote: "
          f"matches={len(hits)} use_count={hits[0]['use_count']}")
    learned = cortex.learn_from_outcome(r3["id"], worked=True)
    hits = cortex.recall("launch checklist", agent="agent-b")
    print(f"learn_from_outcome worked=True: "
          f"success_count={learned['success_count']} "
          f"outcome_score={learned['outcome_score']}; "
          f"next recall score={hits[0]['score']} "
          f"use_count={hits[0]['use_count']}")

    print(f"\nverify_all: {cortex.verify_all()}")
    print(f"stats: {cortex.stats()}")

    with tempfile.TemporaryDirectory() as folder:
        cortex.save(folder)
        loaded = CortexSeedMemory.load(folder)
        print(f"\nsave/load round trip: stats={loaded.stats()}")
        print(f"loaded verify_all: {loaded.verify_all()}")
        hits = loaded.recall("pin at the location", agent="agent-a")
        print(f"loaded recall hits={len(hits)} "
              f"pin_verified={[h['pin_verified'] for h in hits]}")

    print(f"\nforget r3: {cortex.forget(r3['id'])}; "
          f"stats after forget: {cortex.stats()}")
    print(f"demo measured time: {time.perf_counter() - started:.3f}s")


if __name__ == "__main__":
    _demo()
