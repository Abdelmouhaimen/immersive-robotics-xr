# ADR-0002 — XR client: WebXR + Three.js in Meta Quest Browser

- **Status:** PROPOSED (architect recommendation). Awaiting owner approval. On-device behaviour is `UNVERIFIED` until M-02 runs on a real Quest 3.
- **Date:** 2026-11-11
- **Resolves:** ARCH-001.

## Context

The client must render a robot whose physics runs on the host, send head/hand/controller poses back, and later support passthrough, voice and capture. It must be buildable on the current development machine (ADR-0001): Linux, Intel integrated graphics, under 6 GiB free disk.

## Decision

Build the headset client as a **WebXR web application (TypeScript + Three.js, bundled with Vite)** served by the host and opened in Meta Quest Browser. The same application runs in a desktop browser as a non-immersive viewer and, with an emulator, as a headset stand-in during development.

The **wire protocol is client-agnostic** (`specs/api-contracts/wire-message.schema.json`). A native client (Unity, Godot or OpenXR) can be added later without changing the host.

## Evidence gathered 2026-11-11

Tags: **[O]** official documentation read this session; **[C]** community or secondary report; **[A]** assumption. Nothing below was run on a headset.

| Criterion | WebXR in Quest Browser | Unity + Meta XR SDK |
|---|---|---|
| Buildable on this machine | Any browser + Node [O] | Unity's Linux editor lists NVIDIA and AMD GPUs only [O]; Meta lists only Windows and macOS as development hosts [O] |
| Disk | npm project, well under 1 GiB [A] | Roughly 14 GiB with Android support [C] — more than the free disk |
| Test without headset | IWER emulator (MIT) with a Quest 3 preset, hands and controllers [O] | Meta XR Simulator is Windows/macOS only; Link is Windows only [O] |
| Hand tracking | 25 joints per hand plus radius [O]; **no confidence value** [O] | Full hand API including confidence |
| Hand tracking rate | Default 30 Hz; 60 Hz "Fast Motion Mode" has no known web control [O]/[A] | 30 Hz default, 60 Hz Fast Motion Mode available [O] |
| Hands and controllers at once | Reported shipped in Browser 31.4 / 34.1 [C] | Documented [O] |
| Passthrough | `immersive-ar`, plane detection, anchors documented [O] | Yes |
| Camera frames for perception | `getUserMedia` headset-camera permission, about 1280×960 [C]; WebXR raw camera access rejected [C] | Passthrough Camera API up to 1728×1728 at 60 Hz [O] |
| Speech | Web Speech API reported not working [C]; microphone via `getUserMedia` [A] | Platform voice SDK |
| Secure context for development | `adb reverse` + `http://localhost` documented [O]; LAN HTTPS with self-signed certificate documented [O] | Not applicable |
| Iteration loop | Reload a URL | Build and install an APK |
| Refresh rate | Default 72 Hz, `updateTargetFrameRate` [O] | Configurable |

## Why this option

1. It is the only option that can be built and iterated on the current machine. That alone is decisive under DEC-017.
2. It covers everything the first demonstration needs: immersive rendering, hand joints, controllers, a socket to the host.
3. A URL is the lowest-friction way for a judge or researcher to try the system, and the desktop viewer comes for free.
4. ControlAnything (MIT) shows independently that a WebXR + Quest Browser + WebSocket architecture with hand tracking is workable on Quest 3. That is evidence about feasibility only; no code is taken (ADR-0012).

## Known costs, stated plainly

- **Fast strikes are the weak point.** With hands at about 30 Hz and no confidence value, a quick slap is sampled coarsely and partial occlusion is invisible to the application. Consequences: controllers are the precision instrument for fast pushes; hand pushes are specified for slow-to-moderate contact; the contact model (ADR-0005) rate-limits and flags fast motion instead of inventing force. A native client is the upgrade path if measured hand performance is inadequate.
- **Camera resolution for future perception is lower** than the native API. This affects M-15/M-16 (photo-to-scenario, real-object tracking), not the first demonstration.
- **Speech recognition must run on the host** (microphone audio streamed over the socket), because browser speech recognition is not dependable in Quest Browser.
- Browser features change with Quest Browser releases; every on-device claim must cite the browser and OS version it was tested on.

## Alternatives considered

| Option | Verdict |
|---|---|
| Unity + OpenXR + Meta XR SDK | Best device access; not buildable on the current machine. **Upgrade path**, not rejected for ever. |
| Godot + OpenXR vendors plugin | Deploys to Quest from Linux with only the Android SDK [O]; viable native fallback with a smaller footprint than Unity; still needs APK builds and has no desktop-emulated hands. Recorded as the preferred native fallback to evaluate. |
| Meta Immersive Web SDK (IWSDK) | Vite + Three.js + ECS with built-in emulator [O]. Usable as a library choice inside this decision; adoption decided in M-02 after checking its licence file directly and its footprint. |
| Physics in the browser (MuJoCo WASM) | Violates single-authority physics (ADR-0003) and official bindings are work-in-progress [O]. |

## Verification (M-02 gate)

Measured on a real Quest 3, with browser and OS versions recorded: immersive session starts; hand joints and controller poses reach the host; host poses render; round-trip latency and input rate are logged; simultaneous hands + controllers behaviour observed; behaviour on tracking loss observed.

## Revisit when (any one)

- M-02 or M-05 measurements show hand input cannot support a usable push even at moderate speed.
- A required capability (camera resolution, tracking confidence, fast-motion mode) is needed for a milestone and is unavailable in the browser.
- A GPU development machine and enough disk make a native toolchain practical.
