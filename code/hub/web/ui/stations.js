const inventory = {
  mega: ["Weighing tray", "TFT display (optional)", "Tare button (optional)"],
  uno: ["Lab nephelometer", "5 V servo supply", "Servo capacitor", "HW-201 IR sensors (optional)"],
  pit: [],
};

function stationParts(s, el, clock) {
  const page = document.body.dataset.page;
  const parts = s.components.filter((part) => part.station?.toLowerCase() === page);
  for (const name of inventory[page]) {
    if (name.startsWith("HW-201") && s.optical?.s1) continue;
    parts.push({ name, status: s.practice ? "Healthy" : "Unknown" });
  }
  const list = el("stationParts");
  for (const [i, part] of parts.entries()) {
    let row = list.children[i];
    if (!row) {
      row = document.createElement("li");
      for (const tag of ["strong", "b"]) row.append(document.createElement(tag));
      list.append(row);
    }
    const [name, badge] = row.children;
    name.textContent = part.name;
    const status = part.name === "Manual reading" && s.disconnected && s.manualNtu?.length
      ? "Recorded" : part.status;
    badge.textContent = status;
    badge.className = "tag " + status;
  }
  while (list.children.length > parts.length) list.lastChild.remove();
  el("componentTime").textContent = (s.practice ? "Demo · " : "Hub update · ") + clock(s.at);
}

function readings(s, el) {
  const page = document.body.dataset.page;
  const sample = s.disconnected ? s.manualNtu?.at(-1) : s.rows.at(-1);
  const manual = sample?.ntu ?? sample?.entered;
  const scale = s.mega.scale;
  const optics = s.optical;
  const flag = (v, on, off) => v == null ? null : v ? on : off;
  const unit = (v, suffix) => v == null ? null : v + " " + suffix;
  const items = {
    mega: [
      ["HX711 raw", unit(s.mega.raw, "counts")],
      ["Change from tare", unit(scale?.delta, "counts")],
      ["Reported weight", unit(scale?.grams, "g")],
      ["E-stop contact", flag(s.mega.estop, "Open", "Closed")],
      ["Reset edge", flag(s.mega.resetEdge, "Detected", "None")],
    ],
    uno: [
      ["Last manual sample", sample ? (Number.isFinite(Number(manual)) ? unit(manual, "NTU") : "Unreadable") : null],
      ["Turbidity ADC", unit(optics?.adc, "counts")],
      ["Sensor voltage", unit(optics?.volts?.toFixed(2), "V")],
      ["IR sensor 1", optics?.s1],
      ["IR sensor 2", optics?.s2],
      ["IR test grade", optics?.grade],
      ["Reported outlet", s.outlet],
    ],
    pit: [
      ["Level probe", s.pit.level === "full" ? "Full" : s.pit.level === "ok" ? "Probe dry" : null],
      ["Stop input", flag(s.pit.stop, "Pressed", "Released")],
      ["Relay output", s.pit.pump?.toUpperCase()],
      ["Pump flow", "Unmeasured"],
    ],
  }[page];
  const list = el("sensors");
  for (const [i, [label, value]] of items.entries()) {
    let cell = list.children[i];
    if (!cell) {
      cell = document.createElement("div");
      const term = document.createElement("dt");
      term.textContent = label;
      cell.append(term, document.createElement("dd"));
      list.append(cell);
    }
    cell.lastChild.textContent = value ?? "—";
    cell.classList.toggle("missing", value == null || value === "Unmeasured");
  }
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
  if (el("stationParts")) {
    stationParts(s, el, clock);
    readings(s, el);
  }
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
      s.mega.scale?.grams != null ? s.mega.scale.grams + " g" :
        (s.mega.scale?.delta ?? s.mega.raw ?? "—") + " counts",
      "HX711 · Stop input " +
        (s.mega.estop == null ? "unknown" : s.mega.estop ? "active" : "clear"),
    ],
    Uno: [
      s.link,
      s.optical && !s.practice ? "Optical test" : "Outlet " + (s.outlet ?? "unknown"),
      s.optical && !s.practice ? "Diagnostic readings only" : s.disconnected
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
    if (el("sensors") && online) {
      el(id + "Value").textContent = s.practice ? "Demo" : "Receiving";
      el(id + "Detail").textContent = "";
    } else {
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
    }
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
