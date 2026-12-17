// Hidden demo control panel for the local MineLoop hub dashboard.
// Trigger: Alt+Shift+D or 5 rapid clicks on the MineLoop brand header.

const STYLE = `
#ml-demo-drawer {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  width: 380px;
  max-width: 94vw;
  z-index: 9999;
  background: #1b1b24;
  color: #f4f2f7;
  box-shadow: -8px 0 36px rgba(15, 14, 24, 0.45);
  display: flex;
  flex-direction: column;
  font: 13px/1.45 "Segoe UI", system-ui, sans-serif;
  transform: translateX(100%);
  transition: transform 0.2s ease;
  border-left: 1px solid rgba(255, 255, 255, 0.08);
}
#ml-demo-drawer.open { transform: translateX(0); }
#ml-demo-drawer * { box-sizing: border-box; }
.mld-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  background: #252337;
}
.mld-head strong { font-size: 14px; letter-spacing: 0.2px; }
.mld-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: #3a3754;
  color: #e9ddfb;
  margin-left: 8px;
}
.mld-badge.on { background: #1c7c54; color: #dbf5e3; }
.mld-close {
  background: transparent;
  border: 1px solid rgba(255, 255, 255, 0.2);
  color: #fff;
  border-radius: 8px;
  padding: 4px 10px;
  cursor: pointer;
  font-size: 12px;
}
.mld-tabs {
  display: flex;
  gap: 6px;
  padding: 10px 14px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}
.mld-tab {
  flex: 1;
  background: rgba(255, 255, 255, 0.06);
  border: none;
  color: #c8c6d8;
  padding: 7px 8px;
  border-radius: 10px;
  cursor: pointer;
  font-weight: 600;
  font-size: 12px;
}
.mld-tab.active { background: #e9ddfb; color: #1b1b24; }
.mld-body {
  flex: 1;
  overflow-y: auto;
  padding: 14px 16px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.mld-card {
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-radius: 14px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.mld-card h4 {
  margin: 0;
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.7px;
  color: #c8bcff;
}
.mld-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.mld-row label { font-size: 12px; color: #dddbe8; }
.mld-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.mld-btn {
  background: #312f48;
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 10px;
  padding: 7px 10px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
}
.mld-btn:hover { background: #434062; }
.mld-btn.primary { background: #6f9fe6; color: #11131d; border-color: transparent; }
.mld-btn.danger { background: #92241f; border-color: transparent; }
.mld-input, .mld-select {
  background: #12121a;
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 8px;
  padding: 5px 8px;
  font-size: 12px;
  width: 100%;
}
.mld-range-row { display: flex; align-items: center; gap: 8px; }
.mld-range-row input[type="range"] { flex: 1; accent-color: #b48ae8; }
.mld-range-row input[type="number"] { width: 78px; }
.mld-status {
  padding: 8px 14px;
  font-size: 11px;
  color: #bfeee3;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  min-height: 32px;
  background: #16161f;
}
.mld-hint { font-size: 11px; color: #9c9ab0; margin: 0; }
`;

export function mountDemoPanel(onUpdate) {
  if (!["localhost", "127.0.0.1"].includes(location.hostname)) return;

  const style = document.createElement("style");
  style.textContent = STYLE;
  document.head.append(style);

  const drawer = document.createElement("aside");
  drawer.id = "ml-demo-drawer";
  drawer.setAttribute("aria-label", "Demo control panel");
  drawer.hidden = true;
  document.body.append(drawer);

  const OPEN_KEY = "ml_demo_panel_open";
  const TAB_KEY = "ml_demo_panel_tab";
  let open = false;
  let tab = sessionStorage.getItem(TAB_KEY) || "mode";
  let cfg = null;
  let statusText = "Ready · Alt+Shift+D to toggle";

  async function apiDemo(body) {
    const res = await fetch("/api/demo", {
      method: body ? "POST" : "GET",
      headers: { "Content-Type": "application/json", "X-Control": "local" },
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.msg || `HTTP ${res.status}`);
    cfg = data;
    return data;
  }

  async function push(patch, label = "Updated") {
    try {
      statusText = "Saving…";
      render();
      await apiDemo(patch);
      statusText = `${label} · ${new Date().toLocaleTimeString()}`;
      render();
      onUpdate?.();
    } catch (err) {
      statusText = `Error: ${err.message}`;
      render();
    }
  }

  function setOpen(next, immediate = false) {
    open = next;
    try {
      sessionStorage.setItem(OPEN_KEY, open ? "1" : "0");
    } catch {
      // ignore storage errors
    }
    drawer.hidden = false;
    if (immediate) {
      drawer.style.transition = "none";
      drawer.classList.toggle("open", open);
      requestAnimationFrame(() => {
        drawer.style.transition = "";
      });
    } else {
      requestAnimationFrame(() => drawer.classList.toggle("open", open));
    }
    if (open) {
      apiDemo()
        .then(() => {
          statusText = cfg.active ? "Active" : "Live USB monitor";
          render();
        })
        .catch((err) => {
          statusText = `Error: ${err.message}`;
          render();
        });
    } else {
      setTimeout(() => {
        if (!open) drawer.hidden = true;
      }, 220);
    }
  }

  if (sessionStorage.getItem(OPEN_KEY) === "1") {
    setOpen(true, true);
  }

  // Secret trigger 1: Alt+Shift+D (avoids Chrome's Ctrl+Shift+D bookmark shortcut)
  window.addEventListener("keydown", (e) => {
    if (e.altKey && e.shiftKey && e.key.toLowerCase() === "d") {
      e.preventDefault();
      setOpen(!open);
    } else if (e.key === "Escape" && open) {
      setOpen(false);
    }
  });

  // Secret trigger 2: 5 rapid clicks on MineLoop brand header
  const brand = document.querySelector("header strong");
  if (brand) {
    let clicks = [];
    brand.addEventListener("click", () => {
      const now = Date.now();
      clicks = clicks.filter((t) => now - t < 2500);
      clicks.push(now);
      if (clicks.length >= 5) {
        clicks = [];
        setOpen(!open);
      }
    });
  }

  function h(tag, attrs = {}, ...children) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") el.className = v;
      else if (k.startsWith("on") && typeof v === "function") el[k] = v;
      else if (v != null && v !== false) el.setAttribute(k, v === true ? "" : String(v));
    }
    for (const c of children.flat()) {
      if (c == null || c === false) continue;
      el.append(typeof c === "string" ? document.createTextNode(c) : c);
    }
    return el;
  }

  function toggleRow(label, checked, onChange, disabled = false) {
    const input = h("input", { type: "checkbox", disabled });
    input.checked = !!checked;
    input.onchange = () => onChange(input.checked);
    return h("div", { class: "mld-row" }, h("label", {}, label), input);
  }

  function sliderCardRow(label, value, min, max, step, onCommit) {
    const num = h("input", {
      class: "mld-input",
      type: "number",
      min,
      max,
      step,
      value: value ?? "",
    });
    const range = h("input", {
      type: "range",
      min,
      max,
      step,
      value: value ?? min,
    });
    range.oninput = () => {
      num.value = range.value;
    };
    range.onchange = () => onCommit(Number(range.value));
    num.onchange = () => {
      const v = num.value.trim() === "" ? null : Number(num.value);
      if (v != null) range.value = String(v);
      onCommit(v);
    };
    return h(
      "div",
      {},
      h("label", { style: "display:block;margin-bottom:4px;font-size:12px;color:#dddbe8" }, label),
      h("div", { class: "mld-range-row" }, range, num),
    );
  }

  function render() {
    const c = cfg;
    const head = h(
      "div",
      { class: "mld-head" },
      h(
        "div",
        {},
        h("strong", {}, "Local Hub Demo"),
        h("span", { class: `mld-badge ${c?.active ? "on" : ""}` }, c?.active ? "DEMO ON" : "LIVE"),
      ),
      h("button", { class: "mld-close", type: "button", onclick: () => setOpen(false) }, "Close"),
    );

    const tabs = h(
      "div",
      { class: "mld-tabs" },
      ...["mode", "stations", "health"].map((id) =>
        h(
          "button",
          {
            class: `mld-tab ${tab === id ? "active" : ""}`,
            type: "button",
            onclick: () => {
              tab = id;
              try {
                sessionStorage.setItem(TAB_KEY, id);
              } catch {
                // ignore storage errors
              }
              render();
            },
          },
          id === "mode" ? "Mode & Presets" : id === "stations" ? "Stations 1–3" : "Health & GSM",
        ),
      ),
    );

    const body = h("div", { class: "mld-body" });
    if (!c) {
      body.append(h("p", { class: "mld-hint" }, "Loading local hub demo state…"));
    } else if (tab === "mode") {
      body.append(
        h(
          "div",
          { class: "mld-card" },
          h("h4", {}, "Demo Mode"),
          toggleRow(
            "Enable Demo Mode (simulated stations)",
            c.active,
            (v) => push({ active: v }, v ? "Demo mode ON" : "Live USB monitor"),
            !c.can_toggle,
          ),
          !c.can_toggle &&
            h("p", { class: "mld-hint" }, "Live serial ports are attached; mode toggle is locked for safety."),
          toggleRow("Auto-drift sensor readings", c.auto_drift, (v) =>
            push({ auto_drift: v }, v ? "Auto-drift ON" : "Values pinned"),
          ),
        ),
        h(
          "div",
          { class: "mld-card" },
          h("h4", {}, "One-Click Scenarios"),
          h(
            "div",
            { class: "mld-grid" },
            h("button", { class: "mld-btn primary", type: "button", onclick: () => push({ preset: "healthy" }, "Preset: Healthy") }, "Healthy Run"),
            h("button", { class: "mld-btn", type: "button", onclick: () => push({ preset: "high_turbidity" }, "Preset: High Turbidity") }, "High Turbidity → C"),
            h("button", { class: "mld-btn danger", type: "button", onclick: () => push({ preset: "fault_estop" }, "Preset: E-Stop") }, "E-Stop Fault"),
            h("button", { class: "mld-btn", type: "button", onclick: () => push({ preset: "pit_full" }, "Preset: Pit Full") }, "Pit Level Full"),
            h("button", { class: "mld-btn", type: "button", onclick: () => push({ preset: "offline_uno" }, "Preset: Uno Offline") }, "Station 2 Offline"),
            h("button", { class: "mld-btn", type: "button", onclick: () => push({ reset_defaults: true }, "Reset defaults") }, "Reset Defaults"),
          ),
        ),
      );
    } else if (tab === "stations") {
      const ntuVal = h("input", { class: "mld-input", type: "number", step: "0.1", placeholder: "NTU (e.g. 14.5)", value: "14.5" });
      const ntuBatch = h("input", { class: "mld-input", type: "text", placeholder: "Batch (e.g. B-105)", value: "B-105" });
      const ntuJar = h(
        "select",
        { class: "mld-select" },
        h("option", { value: "A" }, "Grade A"),
        h("option", { value: "B" }, "Grade B"),
        h("option", { value: "C" }, "Grade C"),
      );

      const targetSel = h(
        "select",
        { class: "mld-select" },
        ...["A", "B", "C"].map((g) => {
          const opt = h("option", { value: g }, `Grade ${g}`);
          if (c.target === g) opt.selected = true;
          return opt;
        }),
      );
      targetSel.onchange = () => push({ target: targetSel.value }, `Target ${targetSel.value}`);

      const s1Sel = h(
        "select",
        { class: "mld-select" },
        ...["clear", "cloudy", "blocked"].map((v) => {
          const opt = h("option", { value: v }, v);
          if (c.s1 === v) opt.selected = true;
          return opt;
        }),
      );
      s1Sel.onchange = () => push({ s1: s1Sel.value }, `IR S1 = ${s1Sel.value}`);

      const s2Sel = h(
        "select",
        { class: "mld-select" },
        ...["clear", "cloudy", "blocked"].map((v) => {
          const opt = h("option", { value: v }, v);
          if (c.s2 === v) opt.selected = true;
          return opt;
        }),
      );
      s2Sel.onchange = () => push({ s2: s2Sel.value }, `IR S2 = ${s2Sel.value}`);

      const boardSel = h(
        "select",
        { class: "mld-select" },
        ...["NodeMCU", "Uno"].map((v) => {
          const opt = h("option", { value: v }, v);
          if (c.board === v) opt.selected = true;
          return opt;
        }),
      );
      boardSel.onchange = () => push({ board: boardSel.value }, `Pit board = ${boardSel.value}`);

      body.append(
        h(
          "div",
          { class: "mld-card" },
          h("h4", {}, "Station 1 · Mega (Dewatering)"),
          toggleRow("Station 1 Online", c.mega_online, (v) => push({ mega_online: v }, "Mega online")),
          sliderCardRow("Weight (grams)", c.grams ?? 200, 0, 5000, 10, (v) =>
            push({ grams: v }, `Weight ${v ?? "auto"} g`),
          ),
          toggleRow("E-Stop Open (Fault)", c.estop, (v) => push({ estop: v }, `E-Stop ${v ? "OPEN" : "closed"}`)),
          toggleRow("Reset Edge Detected", c.reset_edge, (v) => push({ reset_edge: v }, "Reset edge")),
        ),
        h(
          "div",
          { class: "mld-card" },
          h("h4", {}, "Station 2 · Uno (Grading)"),
          toggleRow("Station 2 Online", c.uno_online, (v) => push({ uno_online: v }, "Uno online")),
          h("div", { class: "mld-row" }, h("label", {}, "Outlet Target"), targetSel),
          sliderCardRow("Turbidity ADC (0–1023)", c.optical_adc ?? 380, 0, 1023, 5, (v) =>
            push({ optical_adc: v }, `ADC ${v ?? "auto"}`),
          ),
          h("div", { class: "mld-grid" }, h("div", {}, h("label", {}, "IR Sensor 1"), s1Sel), h("div", {}, h("label", {}, "IR Sensor 2"), s2Sel)),
          h("div", { class: "mld-grid" }, ntuVal, ntuBatch),
          h(
            "div",
            { class: "mld-grid" },
            ntuJar,
            h(
              "button",
              {
                class: "mld-btn primary",
                type: "button",
                onclick: () =>
                  push(
                    { add_ntu: { ntu: Number(ntuVal.value) || 0, batch: ntuBatch.value, jar: ntuJar.value } },
                    "Added NTU sample",
                  ),
              },
              "+ Add NTU",
            ),
          ),
          h(
            "button",
            { class: "mld-btn", type: "button", onclick: () => push({ clear_rows: true }, "Cleared samples") },
            "Clear Graded Samples",
          ),
        ),
        h(
          "div",
          { class: "mld-card" },
          h("h4", {}, "Station 3 · Pit Node"),
          toggleRow("Station 3 Online", c.pit_online, (v) => push({ pit_online: v }, "Pit online")),
          h("div", { class: "mld-row" }, h("label", {}, "Board"), boardSel),
          toggleRow("Level Probe Full", c.full, (v) => push({ full: v }, `Level ${v ? "FULL" : "ok"}`)),
          toggleRow("Pump Relay Running", c.pump_run, (v) => push({ pump_run: v }, `Pump ${v ? "ON" : "off"}`)),
          toggleRow("Tactile STOP Pressed", c.stop, (v) => push({ stop: v }, `Pit STOP ${v ? "PRESSED" : "released"}`)),
        ),
      );
    } else {
      const faultInput = h("input", {
        class: "mld-input",
        type: "text",
        placeholder: "Custom fault message (empty = healthy)",
        value: c.fault_override ?? "",
      });
      body.append(
        h(
          "div",
          { class: "mld-card" },
          h("h4", {}, "Safety & Fault Override"),
          faultInput,
          h(
            "div",
            { class: "mld-grid" },
            h(
              "button",
              {
                class: "mld-btn danger",
                type: "button",
                onclick: () => push({ fault_override: faultInput.value || "Manual demo fault" }, "Fault set"),
              },
              "Set Fault",
            ),
            h(
              "button",
              {
                class: "mld-btn primary",
                type: "button",
                onclick: () => push({ fault_override: "", estop: false, stop: false }, "Fault cleared"),
              },
              "Clear Fault",
            ),
          ),
        ),
        h(
          "div",
          { class: "mld-card" },
          h("h4", {}, "Laptop Host Metrics Override"),
          h("p", { class: "mld-hint" }, "Leave blank to use real laptop readings."),
          sliderCardRow("CPU (%)", c.cpu ?? 24, 0, 100, 1, (v) => push({ cpu: v }, "CPU")),
          sliderCardRow("RAM (%)", c.ram ?? 48, 0, 100, 1, (v) => push({ ram: v }, "RAM")),
          sliderCardRow("Storage (%)", c.storage ?? 55, 0, 100, 1, (v) => push({ storage: v }, "Storage")),
          sliderCardRow("Temperature (°C)", c.temperature ?? 44, 20, 100, 1, (v) => push({ temperature: v }, "Temp")),
          h(
            "button",
            {
              class: "mld-btn",
              type: "button",
              onclick: () => push({ cpu: null, ram: null, storage: null, temperature: null, uptime: null }, "Real host metrics"),
            },
            "Use Real Host Metrics",
          ),
        ),
        h(
          "div",
          { class: "mld-card" },
          h("h4", {}, "GSM Modem Demo"),
          toggleRow("Modem Connected", c.gsm_connected, (v) => push({ gsm_connected: v }, "GSM connected")),
          toggleRow("SIM Ready", c.gsm_sim_ready, (v) => push({ gsm_sim_ready: v }, "SIM ready")),
          toggleRow("Network Registered", c.gsm_registered, (v) => push({ gsm_registered: v }, "GSM registered")),
          sliderCardRow("Signal CSQ (0–31)", c.gsm_signal ?? 22, 0, 31, 1, (v) => push({ gsm_signal: v ?? 22 }, "GSM CSQ")),
          toggleRow("SMS Delivery Confirmed", c.gsm_delivered, (v) => push({ gsm_delivered: v }, "SMS delivered")),
        ),
      );
    }

    const footer = h("div", { class: "mld-status" }, statusText);
    drawer.replaceChildren(head, tabs, body, footer);
  }
}
