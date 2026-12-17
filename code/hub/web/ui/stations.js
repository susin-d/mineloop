const inventory = {
  mega: [
    ["Weighing tray", "No position feedback"],
    ["TFT display", "Optional · no display feedback"],
    ["Tare button", "Optional · no input report"],
  ],
  uno: [
    ["Lab nephelometer", "Read manually by the operator"],
    ["5 V servo supply", "No voltage telemetry"],
    ["Servo capacitor", "No electrical monitoring"],
    ["HW-201 IR sensors", "Optional demo setup · no live input"],
  ],
  pit: [],
};

function stationParts(s, el, clock) {
  const page = document.body.dataset.page;
  const parts = s.components.filter((part) => part.station?.toLowerCase() === page);
  for (const [name, detail] of inventory[page]) {
    parts.push({ name, detail, status: "Unknown" });
  }
  const list = el("stationParts");
  for (const [i, part] of parts.entries()) {
    let row = list.children[i];
    if (!row) {
      row = document.createElement("li");
      for (const tag of ["strong", "span", "b"]) row.append(document.createElement(tag));
      list.append(row);
    }
    const [name, detail, badge] = row.children;
    name.textContent = part.name;
    detail.textContent = part.detail;
    badge.textContent = part.status;
    badge.className = "tag " + part.status;
  }
  while (list.children.length > parts.length) list.lastChild.remove();
  el("componentTime").textContent = (s.practice ? "Simulation · " : "Hub update · ") + clock(s.at);
}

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
  if (el("stationParts")) stationParts(s, el, clock);
  const data = {
    Pit: [
      s.pit.link,
      "Relay " + (s.pit.pump ?? "unknown"),
      s.pit.board +
        (el("stationParts") ? "" : " · Level " + (s.pit.level ?? "unknown")) +
        (el("stationParts") || s.pit.stop == null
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
