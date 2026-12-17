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
  if (el("level")) {
    const pit = s.pit;
    el("level").textContent = pit.link ? pit.level ?? "Unknown" : "Unknown";
    el("stopInput").textContent =
      !pit.link || pit.stop == null ? "Unknown" : pit.stop ? "Pressed" : "Released";
  }
  const data = {
    Pit: [
      s.pit.link,
      "Relay " + (s.pit.pump ?? "unknown"),
      s.pit.board +
        (el("level") ? "" : " · Level " + (s.pit.level ?? "unknown")) +
        (el("level") || s.pit.stop == null
          ? ""
          : s.pit.stop ? " · STOP pressed" : " · STOP released") +
        (s.disconnected ? "" : " · Request " + s.pit.cmd),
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
      s.disconnected
        ? "Outlet reported by board"
        : "Grade request " + s.target + " · Manual grading",
    ],
  };
  for (const [name, [online, value, detail]] of Object.entries(data)) {
    const id = name.toLowerCase();
    if (!el(id + "Value")) continue;
    const matches = s.ports.filter((p) => p.station === name);
    const found = matches.length > 0;
    const label = matches.map((p) => p.port + " · " + p.status).join(" / ");
    el(id + "Port").textContent =
      label ||
      (name === "Pit" && !s.disconnected ? "Signed Wi-Fi" : "No USB port");
    el(id + "Value").textContent = online
      ? value
      : found
        ? "No reading"
        : "Offline";
    el(id + "Detail").textContent = online
      ? detail
      : s.disconnected
        ? found
          ? "Waiting for valid station data"
          : "Hardware disconnected"
        : "Waiting for fresh telemetry";
    if (el("frame"))
      el("frame").textContent = s.reported[name]
        ? "Last report " +
          clock(s.reported[name]) +
          (s.frames[name] ? " · Frame " + s.frames[name] : "")
        : "No report yet";
  }
}
export function bindInputs(el, act) {
  if (el("grade"))
    el("grade").onsubmit = (e) => {
      e.preventDefault();
      if (el("route").disabled) return;
      act("grade", { batch: el("batch").value, ntu: el("ntu").value });
      el("ntu").value = "";
    };
}
