# Scenario and interaction examples — inputs to future specs, not working software

**These are illustrative behavior examples** and unapproved schema sketches. Claude should convert them to typed contracts, acceptance tests and milestone assignments. Do not claim any example can run yet.

## Example A — Natural language robot test

**User says:** "Walk Microduck forward on low-friction ground. Push it from the right after two seconds. Tell me whether it recovered."

**Desired process:**
1. Agent parses intent as robot `Microduck`, task `walk`, surface condition `low friction`, disturbance `right-sided lateral push`, start `2 seconds`.
2. If values are omitted, agent either proposes explicitly labeled safe defaults or asks for confirmation only if safety/meaning depends on an unresolved value.
3. Typed validation rejects unsupported parameter combinations; model/scene versions are pinned.
4. Simulator runs a baseline and logs the actual applied force/impulse, fall state, recovery time and run identifiers.
5. Report shows **input specification, measured simulated outcomes and uncertainty**, not an ungrounded narrative.

**Required negative case:** "Apply ten billion newtons" must be rejected or bounded with explicit explanation; no silent clamping that misleads the user.

## Example B — Human pushes virtual Microduck in Quest 3

**User action:** reach toward robot using tracked right hand, press into its virtual body and release.

**Desired process:**
1. Convert hand pose to world frame using calibration; track status and input timestamp.
2. Detect actual proxy contact vs near miss; calculate a bounded **virtual** contact perturbation and log mapping version.
3. Authoritative MuJoCo solver applies the disturbance and integrates the robot state under its control policy.
4. Stream updated robot state to Quest and display meaningful response without scripted falling.
5. Record scenario/policy/seed, interaction trajectory and tracking gaps for replay.

**Required negative cases:** tracking temporarily lost; user passes hand through body too quickly; no contact; network drops; simulator behind VR updates. The system must not invent an impossible force or misrepresent dropouts.

## Example C — Voice creates a physics ball in hand

**User says:** "Make a lightweight red ball in my right hand."

**Desired process:** generated object has validated mass/size/collider/material; initial pose is consistent with right-hand pose; user can hold/release/throw it; gravity and contact are authoritative; the object can collide with a robot only within valid parameters. If the hand isn't tracked, show a clear alternative/retry rather than spawning at an arbitrary point.

## Example D — Confirm a real object with the other hand

**User action:** holds a real ball, looks at it, makes a confirming gesture with other hand.

**Desired process:** perception proposes object segmentation/identity and position with confidence, requests explicit user confirmation, and then creates a virtual counterpart. Tracking uncertainty/occlusion is visible. If physical ball pose is not actually tracked, disclose hand-relative approximation, not false 6-DoF precision.

## Example E — Future failure-to-training loop

**User says:** "Use these side-push failures to improve Microduck's balance."

**Desired process:** once **real PPO support exists on native Windows** the system builds a bounded training set and perturbation distribution, launches a tracked job, produces a new checkpoint, verifies against targeted/held-out/nominal evaluations, and only offers policy promotion if regression gates pass. Training requires evidence of a changed learned checkpoint and independently measured outcomes. Until then, the command must say “training is not available in this build,” not fake a job.

## Example F — Future dataset capture

**User says:** "Record how I interact with these objects for a research dataset."

**Desired process:** visible opt-in and recording indicator; synchronized head pose, hand joints, virtual object and robot events; optional video, separate consent; export includes sample rates, frame transforms, timestamps, gap masks, capture version and privacy metadata. To train a robot, subsequent retargeting and embodiment-specific action mapping remain necessary.
