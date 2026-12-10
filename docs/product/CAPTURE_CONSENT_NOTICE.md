# Motion-capture consent notice `capture-notice@1.0` (approved for the proof of concept)

Status: **approved by the owner on 2026-11-28 for the proof of concept (DEC-024).** The scopes are head pose, hand joints, controller pose and buttons, and simulation events. Video and audio are not offered or stored. Recordings are kept until deleted. There is no licence for now. In the product, the desktop **Recording** step and the headset **REC** pad show these points; pressing Record with the scopes shown is the opt-in.

---

**Record your movements for a dataset?** (notice version `capture-notice@1.0`)

This records how you move while you use the bench, so it can be studied later. It is off unless you turn it on here.

Choose what to record (each one separately):

- [ ] **Head position and direction**: where your head is and which way it points. Not your face, expression or eyes; this headset does not provide them.
- [ ] **Hand joints**: the positions of your finger and hand joints when hand tracking is on.
- [ ] **Controller positions and buttons**.
- [ ] **What happened in the simulation**: pushes, objects, the robot's state, on the simulation clock.
- Passthrough camera video and audio are **not recorded** in this version.

What happens to the recording:

- It stays on this computer (`runs/captures/`). Nothing is uploaded or sent to any online service.
- It is labelled with a code you choose, not your name or email.
- A red **RECORDING** sign is shown in the headset and on the desktop the whole time. The **REC** pad on the bench, or **Stop recording** on the desktop, ends it at once.
- Gaps where tracking was lost are kept as gaps. Nothing is filled in or guessed.
- You can delete a recording at any time from the desktop. Deleting removes every file of that recording.
- This is raw human motion, not robot actions. Using it to teach a robot would need further processing that this tool does not do.

[ Record what I ticked ]  [ No thanks ]

---

## Owner decisions (2026-11-28, DEC-024)

1. Wording approved for the proof of concept as `capture-notice@1.0`.
2. Retention: keep until deleted by hand (`delete_after: manual`).
3. Passthrough video and audio: not offered and not stored.
4. Export: allowed as a zip from the desktop; no licence attached for now (`export_license` absent).
