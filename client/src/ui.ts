// Small UI helpers shared by the workspaces: segmented controls, an in-page dialog (instead of browser prompt/alert), icons.

export const ICON = {
  speaker: `<svg viewBox="0 0 24 24"><path d="M4 9v6h4l5 4V5L8 9H4z"/><path d="M16.5 8.5a5 5 0 0 1 0 7"/></svg>`,
  film: `<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9l5 3-5 3z"/></svg>`,
  download: `<svg viewBox="0 0 24 24"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>`,
  page: `<svg viewBox="0 0 24 24"><path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/></svg>`,
  wrench: `<svg viewBox="0 0 24 24"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.2L4 16.8V20h3.2l5.3-5.3a4 4 0 0 0 5.2-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/></svg>`,
};

export const esc = (s: unknown) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);

/** Segmented control: buttons with data-v inside an element with data-value. */
export function initSeg(el: HTMLElement, onChange?: (v: string) => void) {
  el.querySelectorAll<HTMLButtonElement>("button").forEach((b) => (b.onclick = () => setSeg(el, b.dataset.v!, onChange)));
}
export function setSeg(el: HTMLElement, v: string, onChange?: (v: string) => void) {
  el.dataset.value = v;
  el.querySelectorAll<HTMLButtonElement>("button").forEach((x) => x.classList.toggle("on", x.dataset.v === v));
  onChange?.(v);
}

/** In-page dialog. Resolves to the input text (or "" when there is no input) on OK, null on cancel. */
export function dialog(opts: { title: string; body: string; input?: { value?: string; placeholder?: string }; ok?: string; danger?: boolean; cancel?: boolean }): Promise<string | null> {
  const d = document.getElementById("dlg") as HTMLDialogElement;
  const inp = document.getElementById("dlg-input") as HTMLInputElement;
  const ok = document.getElementById("dlg-ok") as HTMLButtonElement;
  (document.getElementById("dlg-title") as HTMLElement).textContent = opts.title;
  (document.getElementById("dlg-body") as HTMLElement).innerHTML = opts.body;
  inp.style.display = opts.input ? "block" : "none";
  inp.value = opts.input?.value ?? ""; inp.placeholder = opts.input?.placeholder ?? "";
  ok.textContent = opts.ok ?? "OK";
  ok.className = `btn ${opts.danger ? "danger" : "primary"}`;
  (d.querySelector('button[value="cancel"]') as HTMLElement).style.display = opts.cancel === false ? "none" : "";
  d.returnValue = "";
  inp.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); d.close("ok"); } };   // Enter = OK, not the first (Cancel) button
  d.showModal();
  if (opts.input) inp.focus();
  return new Promise((resolve) => d.addEventListener("close", () => resolve(d.returnValue === "ok" ? inp.value : null), { once: true }));
}
export const notice = (title: string, body: string) => dialog({ title, body, cancel: false });
