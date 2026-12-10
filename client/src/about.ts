// About panel (M-07 scope): licences, attributions, what is real and what is estimated. Facts here come from the asset
// and policy manifests (assets/manifests/*.json), package manifests and the evidence rules; versions are read live.
import { openWide } from "./protocol";
import { esc } from "./ui";

export async function showAbout() {
  let health: any = {}, robot: any = {};
  try { [health, robot] = await Promise.all([fetch("/api/health").then((r) => r.json()), fetch("/api/robot").then((r) => r.json())]); } catch { /* offline page */ }
  const attribution = robot?.scene?.attribution ?? robot?.attribution ?? "";
  openWide("About this test bench", `
    <p><b>Robot test bench</b> (working name) ${esc(health.version ?? "")} · an independent research tool. Not affiliated with Pollen Robotics,
    Hugging Face, Meta, Google DeepMind, OpenAI or Deepgram.</p>
    <h4>What is real here</h4>
    <ul class="small">
      <li>Physics: MuJoCo, run on this computer; the page and the headset only draw what the host computed.</li>
      <li>Robot behaviour: Pollen Robotics' pre-trained Microduck policies (ONNX), run unmodified. Nothing shown was trained here unless a policy is marked "trained here".</li>
      <li>Scripted pushes are applied exactly as specified. Hand and controller pushes are <b>estimates</b>: the headset reports where a fingertip or controller is, never how hard it pushes; a contact model turns that into a simulated contact force, labelled with its id and version.</li>
      <li>Results are simulation results. They do not say how the physical robot would behave.</li>
    </ul>
    <h4>Third-party material</h4>
    <table class="pt-table"><thead><tr><th>Component</th><th>Licence</th><th>Notes</th></tr></thead><tbody>
      <tr><td>Microduck simulation code and MJCF (pollen-robotics/microduck_rl)</td><td>Apache-2.0</td><td>Fetched at a pinned revision, not redistributed</td></tr>
      <tr><td>Microduck 3D meshes (STL)</td><td>CC BY-NC-SA 4.0</td><td><b>Non-commercial, share-alike.</b> © Pollen Robotics. ${esc(attribution)}</td></tr>
      <tr><td>Microduck policies (pollen-robotics/microduck-policies)</td><td>Apache-2.0</td><td>Upstream pre-trained, digests in the policy manifests</td></tr>
      <tr><td>MuJoCo (Google DeepMind)</td><td>Apache-2.0</td><td>Physics engine</td></tr>
      <tr><td>BAM actuator model (Rhoban/bam)</td><td>Apache-2.0</td><td>Motor model used in training and here</td></tr>
      <tr><td>ONNX Runtime (Microsoft)</td><td>MIT</td><td>Policy inference</td></tr>
      <tr><td>three.js</td><td>MIT</td><td>3D drawing in the page and the headset</td></tr>
      <tr><td>IWER (Meta)</td><td>MIT</td><td>Headset emulator, development only (<code>?xr=emulate</code>); everything it produces is labelled MOCK</td></tr>
      <tr><td>FastAPI, Uvicorn, NumPy, jsonschema, cryptography</td><td>MIT / BSD / Apache-2.0</td><td>Host server and tools</td></tr>
    </tbody></table>
    <h4>Remote services (only when configured, owner-approved)</h4>
    <ul class="small">
      <li>OpenAI: writes scenario proposals from text, reads photos of places, plans probing and challenges. Its output is data that is validated against fixed bounds; it never runs as code. Status: ${health.providers?.openai ? "configured" : "not configured"}.</li>
      <li>Deepgram: speech to text and text to speech. Status: ${health.providers?.deepgram ? "configured" : "not configured"}.</li>
      <li>Nothing from the headset (poses, hands, room) is sent to either service.</li>
    </ul>
    <h4>Evidence labels</h4>
    <p class="small">LIVE SIMULATION, REPLAY, MOCK (emulated input), ESTIMATED (model-based force), TESTED_ON_LINUX, TESTED_ON_QUEST: each claim on screen carries the label of what was actually run. See <code>docs/validation/EVIDENCE_RULES.md</code>.</p>`);
}
