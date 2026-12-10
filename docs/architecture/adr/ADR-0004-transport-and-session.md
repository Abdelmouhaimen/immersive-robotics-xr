# ADR-0004 — Transport and session: WebSocket, versioned JSON messages, local-only by default

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval. On-device behaviour `UNVERIFIED` until M-02.
- **Date:** 2026-11-11
- **Resolves:** ARCH-002 (transport).

## Decision

1. **One WebSocket per client** to the host process. The host also serves the client web application over HTTP(S) from the same origin.
2. **Messages are JSON text frames** in a versioned envelope (`wire-message.schema.json`). Every inbound message is schema-validated before use; invalid messages are rejected with an `error` reply and counted.
3. **Two supported connection modes**, both local:
   - **USB (default for development):** `adb reverse tcp:<port> tcp:<port>`, headset opens `http://localhost:<port>`. `localhost` is a secure context, so WebXR works without certificates. Documented by Meta as a development workflow.
   - **Wi-Fi LAN:** host serves HTTPS/WSS with a locally generated self-signed certificate; the user accepts it once on the headset. Requires a short-lived pairing token shown on the host.
4. **Bind to loopback by default.** LAN listening is an explicit opt-in flag. The host never contacts any external service on its own.
5. **Rates (initial values, to be confirmed by measurement):** state snapshots at 60 Hz; XR input at the client's frame rate (expected 72–90 Hz, with hand joints updating at about 30 Hz underneath); time-sync exchange once per second.
6. **Time synchronisation:** NTP-style request/response over the same socket gives `clock_offset_ms` and an uncertainty of half the round trip. Both are logged with every latency figure.
7. **Liveness:** if no input arrives for `stale_input_s` (contact mapping parameter), proxies disengage. If the socket closes, the host issues an internal `estop` for that participant, keeps the run journal consistent, and continues or pauses according to run settings. Reconnection starts a new input stream within the same session; it never resumes a half-applied push.
8. **Binary encoding is a measured optimisation, not a starting point.** Snapshot size for one small robot at 60 Hz is a few hundred kilobytes per second as JSON. If M-04 measurements show serialisation or bandwidth is a bottleneck, a binary snapshot frame is introduced under a new message type without changing semantics.

> **Note 2026-11-27 (DEC-022):** the owner cannot enable developer mode on the available Quest, so the **Wi-Fi LAN mode is the default route to the headset** and USB is optional. Implemented as `irsp serve --lan` (`host/irsp/server/lan.py`): self-signed certificate regenerated when the LAN addresses change, 6-digit pairing code per start, cookie-gated HTTP and WebSocket, Origin check, lockout after 10 wrong codes. Loopback stays the default bind; `--lan` is the explicit opt-in.

## Why WebSocket and JSON first

- Available in every browser, including Quest Browser, without extra permissions; trivially testable from a Python test harness, which matters for deterministic integration tests without a headset.
- JSON is inspectable in browser dev tools and in journals; the same schemas validate wire messages and stored records.
- Head-of-line blocking (TCP) matters on lossy Wi-Fi. USB tethering avoids it for development and demonstrations. If Wi-Fi jitter proves unacceptable, WebRTC data channels or WebTransport are the documented upgrade, kept behind the same message schema.

## Alternatives considered

| Option | Why not now |
|---|---|
| WebRTC data channel (unreliable, unordered) | Better on Wi-Fi; needs signalling and is harder to test headlessly. Upgrade path. |
| WebTransport | Support in Quest Browser is an assumption, not verified. |
| Binary protocol (MessagePack / FlatBuffers) from day one | Premature; costs inspectability before any measurement shows a need. |
| HTTP polling | Latency. |

## Security notes (detail in THREAT_MODEL.md)

Loopback default; pairing token for LAN; origin check on the WebSocket upgrade; schema validation and size limits on every message; no message type can carry code or file paths.

## Verification

`REQ-API-*` and `REQ-XRR-*`. M-02 measures round-trip latency, jitter and input rate over USB and over Wi-Fi on a real Quest 3 and records browser and OS versions.
