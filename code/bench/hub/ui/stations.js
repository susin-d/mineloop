export function stations(s, el, clock) {
  const locked = !!s.fault || !s.commissioned;
  const set = (id, value) => {
    if (el(id)) el(id).disabled = value;
  };
  set(
    "run",
    locked ||
      s.pit.level !== "ok" ||
      s.pit.cmd === "run" ||
      s.pit.pump !== "off",
  );
  set("reset", !s.fault || !s.commissioned);
  set("ack", !s.fault || s.ack);
  set("route", locked);
  if (el("grade"))
    document.querySelector("[data-act=unreadable]").disabled = locked;
  const data = {
    Pit: [
      s.pit.link,
      "Relay " + (s.pit.pump ?? "unknown"),
      s.pit.board +
        " · Level " +
        (s.pit.level ?? "unknown") +
        " · Request " +
        s.pit.cmd,
    ],
    Mega: [
      s.mega.link,
      (s.mega.raw ?? "—") + " counts",
      "HX711 · Stop input " +
        (s.mega.estop == null ? "unknown" : s.mega.estop ? "active" : "clear"),
    ],
    Uno: [
      s.link,
      "Outlet " + (s.outlet ?? "unknown"),
      "Grade request " + s.target + " · Manual grading",
    ],
  };
  for (const [name, [online, value, detail]] of Object.entries(data)) {
    const id = name.toLowerCase();
    if (!el(id + "Value")) continue;
    el(id + "Value").textContent = online ? value : "Offline";
    el(id + "Detail").textContent = online
      ? detail
      : "Waiting for fresh telemetry";
    if (el("frame"))
      el("frame").textContent = s.reported[name]
        ? "Last report " +
          clock(s.reported[name]) +
          " · Frame " +
          (s.frames[name] ?? "—")
        : "No report yet";
  }
}
export function bindInputs(el, act) {
  document
    .querySelectorAll("[data-input]")
    .forEach(
      (b) =>
        (b.onclick = () =>
          act("simulate", {
            name: b.dataset.input,
            value: JSON.parse(b.value),
          })),
    );
  if (el("counts"))
    el("counts").onsubmit = (e) => {
      e.preventDefault();
      act("simulate", { name: "raw", value: el("raw").valueAsNumber });
    };
  if (el("grade"))
    el("grade").onsubmit = (e) => {
      e.preventDefault();
      if (el("route").disabled) return;
      act("grade", { batch: el("batch").value, ntu: el("ntu").value });
      el("ntu").value = "";
    };
}
