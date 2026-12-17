import { mountAssistant } from "./assistant.js";

if (["localhost", "127.0.0.1"].includes(location.hostname)) {
  mountAssistant(async (message) => {
    const response = await fetch("/assistant", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-Control": "local"},
      body: JSON.stringify({ message }),
    });
    if (response.status === 401) throw new Error("Sign in to use the assistant.");
    const data = await response.json();
    if (!response.ok) throw new Error(data.msg);
    return data;
  }, "Hub " + document.title, {
    stt: async (audio) => {
      const response = await fetch("/assistant/stt", {
        method: "POST",
        headers: {"Content-Type": audio.type || "audio/webm", "X-Control": "local"},
        body: audio,
      });
      if (response.status === 401) throw new Error("Sign in to use voice input.");
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.msg || "Deepgram STT unavailable.");
      return data;
    },
    tts: async (text) => {
      const response = await fetch("/assistant/tts", {
        method: "POST",
        headers: {"Content-Type": "application/json", "X-Control": "local"},
        body: JSON.stringify({ text }),
      });
      if (response.status === 401) throw new Error("Sign in to use voice output.");
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.msg || "Deepgram TTS unavailable.");
      }
      return response.blob();
    },
  });
}

import { stations, bindInputs } from "./stations.js";
import { tools } from "./tools.js";
import { mountDemoPanel } from "./demo_panel.js";

const el = (id) => document.getElementById(id),
  put = (id, v) => (el(id).textContent = v);
const clock = (t) => new Date(t * 1000).toLocaleTimeString();
let state,
  active = true,
  busy = false,
  last = Date.now();
function make(tag, text, cls = "") {
  let n = document.createElement(tag);
  n.textContent = text;
  n.className = cls;
  return n;
}

function access(view, control, disconnected) {
  active = view;
  el("panel").hidden = !view;
  el("login").hidden = control || disconnected;
  el("logout").hidden = !control || disconnected;
  document.querySelector("nav").hidden = !view;
  document
    .querySelectorAll("[data-control],[data-act=stop]")
    .forEach((n) => (n.hidden = !control));
  document
    .querySelectorAll("[data-disconnected]")
    .forEach((n) => (n.hidden = !disconnected));
  if (!view) state = null;
}
const healthGroups = {
  Laptop: ["Hub host", "CPU", "RAM", "Storage", "Temperature", "Uptime"],
  GSM: ["GSM modem", "SIM status", "Signal strength", "Network registration"],
};

function parts() {
  if (!state) return;
  const filter = el("filter").value;
  const checks = new Map(
    state.components.filter((c) => !c.station && (!filter || c.status === filter))
      .map((c) => [c.name, c]),
  );
  const groups = document.createDocumentFragment();
  for (const [title, names] of Object.entries(healthGroups)) {
    const grid = make("div", "", "grid");
    for (const name of names) {
      const c = checks.get(name);
      if (!c) continue;
      const box = make("article", "");
      const row = make("div", "", "row");
      row.append(
        make("strong", c.name),
        make("b", c.status, "tag push " + c.status),
      );
      box.append(
        row,
        make("p", c.detail),
        make("small", c.at ? "Last report " + clock(c.at) : "No sample"),
      );
      if (name === "CPU" || name === "RAM") {
        appendTrend(box, state.samples.map((sample) => sample[name]));
      }
      grid.append(box);
    }
    if (grid.childElementCount) groups.append(make("h2", title), grid);
  }
  el("parts").replaceChildren(groups);
  if (!el("parts").childElementCount) put("parts", "No matching checks");
}
if (el("filter")) el("filter").onchange = parts;
function chart(name, vals) {
  let box = make("article", "");
  box.append(make("strong", name), make("output", vals.at(-1) ?? "—"));
  appendTrend(box, vals);
  return box;
}
function appendTrend(box, vals) {
  const valid = vals.filter(Number.isFinite);
  if (!valid.length) {
    box.append(make("p", "Awaiting readings"));
    return;
  }
  let lo = Math.min(...valid),
    hi = Math.max(...valid);
  let svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 240 80");
  let line = document.createElementNS(svg.namespaceURI, "path"),
    d = "",
    pen = false;
  vals.forEach((v, i) => {
    if (!Number.isFinite(v)) {
      pen = false;
      return;
    }
    d +=
      (pen ? "L" : "M") +
      (3 + (234 * i) / Math.max(1, vals.length - 1)) +
      " " +
      (hi === lo ? 40 : 74 - (68 * (v - lo)) / (hi - lo)) +
      " l.1 0 ";
    pen = true;
  });
  line.setAttribute("d", d);
  line.setAttribute("fill", "none");
  line.setAttribute("stroke", "#257de0");
  line.setAttribute("stroke-width", "3");
  line.setAttribute("stroke-linecap", "round");
  svg.append(line);
  box.append(
    svg,
    make(
      "small",
      "Range " + lo + " – " + hi + " · " + valid.length + " samples",
    ),
  );
}
function render(s) {
  if (
    !state ||
    state.canControl !== s.canControl ||
    state.disconnected !== s.disconnected
  )
    access(true, s.canControl, s.disconnected);
  state = s;
  last = Date.now();
  document.body.classList.remove("stale");
  put("notice", "");
  const live = [s.link, s.mega.link, s.pit.link].filter(Boolean).length;
  const gsm = s.ports.some((port) => port.station === "GSM");
  const mode = s.disconnected ? (gsm ? "USB · GSM STATUS" : "") : "BENCH · LOCAL";
  el("mode").hidden = !mode;
  put("mode", mode);
  const count = (k) => s.components.filter((x) => x.status === k).length;
  const bad = s.fault || count("Fault") || count("Offline"),
    warn = count("Warning") || count("Unknown");
  el("summary").className = bad ? "bad" : warn ? "warn" : "";
  const compact = s.disconnected || !!document.body.dataset.page;
  el("summary").classList.toggle("compact", compact);
  put(
    "title",
    s.disconnected
      ? live
        ? live + " of 3 stations reporting"
        : "No station reports"
      : s.fault
        ? "Safety lock active"
        : bad
          ? "Fault or offline component"
          : warn
            ? "Checks need attention"
            : "All checks passed",
  );
  put(
    "operation",
    compact
      ? s.scanError || ""
      : "Pump request " +
          s.pit.cmd +
          " · Relay " +
          (s.pit.pump ?? "unknown") +
          " · Grade request " +
          s.target +
          " · Uno report " +
          (s.outlet ?? "unknown"),
  );
  put(
    "issues",
    compact
      ? ""
      : s.components
          .filter((c) => ["Fault", "Offline"].includes(c.status))
          .map((c) => c.name + " · " + c.status)
          .join(" / "),
  );
  put(
    "alarm",
    [
      s.fault,
      s.ack ? "Acknowledged" : "",
      s.resetPending ? "Press Mega D4 now" : "",
      !s.disconnected && !s.commissioned ? "Commissioning required" : "",
    ]
      .filter(Boolean)
      .join(" · "),
  );
  put(
    "updated",
    "Updated " +
      clock(s.at) +
      " · " +
      ["Healthy", "Warning", "Fault", "Offline", "Unknown"]
        .map((x) => count(x) + " " + x)
        .join(" / "),
  );

  document.querySelectorAll("[data-act]").forEach((b) => (b.disabled = false));
  stations(s, el, clock);
  if (el("parts")) parts();
  if (el("loadTrend")) {
    const metric = s.mega.scale?.grams != null ? "grams" :
      s.mega.scale?.delta != null ? "delta" : "raw";
    const labels = { grams: "Weight (g)", delta: "Change from tare (counts)", raw: "HX711 counts" };
    el("loadTrend").replaceChildren(
      chart(labels[metric], s.samples.map((sample) =>
        metric === "raw" ? sample.raw : sample.scale?.[metric])),
    );
  }
  if (el("grades") && s.disconnected) {
    const samples = s.manualNtu ?? [];
    el("grades").replaceChildren(
      ...samples.slice(-5).reverse().map((r) => {
        const li = make("li",
          new Date(r.at * 1000).toLocaleString() + " · " + r.ntu + " NTU" +
          (r.batch ? " · " + r.batch : "") + " ");
        const edit = make("button", "Edit");
        edit.type = "button";
        edit.onclick = () => window.editLab?.(r);
        const del = make("button", "Delete");
        del.type = "button";
        del.onclick = () => window.deleteLab?.(r);
        li.append(edit, " ", del);
        return li;
      }),
    );
    if (!samples.length) put("grades", s.manualNtu ? "No lab readings saved yet." : "Local storage unavailable.");
    el("ntuTrend").replaceChildren(chart("Manual NTU", samples.map((r) => r.ntu)));
  } else if (el("grades")) {
    el("grades").replaceChildren(
      ...s.rows.slice(-5).reverse().map((r) =>
        make("li", r.time + " · " + r.entered + " NTU → " + r.jar +
          (r.confirmed ? " · Board reported" : " · Unconfirmed")),
      ),
    );
    if (!s.rows.length) put("grades", "No samples graded this session.");
  }
  if (el("ntuTrend") && !s.disconnected)
    el("ntuTrend").replaceChildren(
      chart("Manual NTU", s.rows.slice(-60).map((r) =>
        r.entered == null || String(r.entered).trim() === "" ? null : Number(r.entered),
      )),
    );
  if (!el("events")) return;
  el("events").replaceChildren(
    ...s.events.map(([t, a, d]) =>
      make("li", clock(t) + " · " + a + " · " + d),
    ),
  );
  el("readings").replaceChildren(
    ...[...s.rows]
      .reverse()
      .map((r) =>
        make(
          "li",
          r.time +
            " · " +
            r.entered +
            " → " +
            r.jar +
            " · " +
            (r.confirmed ? "Board reported" : "Unconfirmed"),
        ),
      ),
  );
  if (!s.events.length) put("events", "No activity this session");
  if (!s.rows.length) put("readings", "No readings this session");
  el("csv").hidden = !s.rows.length;
}
async function api(path, body) {
  let r = await fetch("/" + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", "X-Control": "local" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(3500),
  });
  if (r.status === 401) {
    if (path !== "login") {
      access(false, false, false);
      if (path !== "state") active = true;
    }
    throw Error("Sign in required. Check your password.");
  }
  if (!r.ok)
    throw Error(
      (await r.json().catch(() => ({}))).msg ||
        "Request rejected (" + r.status + ")",
    );
  return r.json();
}
async function poll() {
  if (!active || busy) return;
  busy = true;
  try {
    let data = await api("state");
    if (active) {
      render(data);
      await refresh(data);
    }
  } catch (e) {
    put("notice", e.message);
  } finally {
    busy = false;
  }
}
async function act(path, data = {}) {
  try {
    put("feedback", "");
    await api(path, data);
    if (path === "login" || path === "logout") {
      active = true;
      await poll();
      return;
    }
    if (active) {
      put("feedback", "Request accepted · check board reports");
      await poll();
    } else put("notice", "");
  } catch (e) {
    put(
      path === "login" ? "loginError" : !active ? "notice" : "feedback",
      e.message,
    );
  }
}
el("login").onsubmit = (e) => {
  e.preventDefault();
  put("loginError", "");
  act("login", { password: el("password").value });
  el("password").value = "";
};
el("logout").onclick = () => act("logout");
const refresh = tools(el, api, make, clock);
mountDemoPanel(() => poll());
bindInputs(el, act);
if (el("labEntry")) {
  const form = el("labEntry");
  const save = el("saveLab");
  form.oninput = () => put("labMessage", "");
  const cancel = el("cancelLab");
  const endEdit = () => {
    delete form.dataset.at;
    save.textContent = "Save reading";
    cancel.hidden = true;
    el("labBatch").value = "";
  };
  cancel.onclick = () => {
    endEdit();
    el("labNtu").value = "";
    put("labMessage", "Edit cancelled.");
  };
  window.editLab = (r) => {
    form.dataset.at = String(r.at);
    el("labNtu").value = r.ntu;
    el("labBatch").value = r.batch ?? "";
    save.textContent = "Update reading";
    cancel.hidden = false;
    put("labMessage", "Editing reading from " + new Date(r.at * 1000).toLocaleString() + ".");
    el("labNtu").focus();
  };
  window.deleteLab = async (r) => {
    if (!state?.disconnected) return;
    if (!confirm("Delete the " + r.ntu + " NTU reading from " +
      new Date(r.at * 1000).toLocaleString() + "? This cannot be undone.")) return;
    put("labMessage", "Deleting…");
    try {
      const result = await api("api/manual-ntu", { at: r.at, delete: true });
      if (state?.disconnected) render({ ...state, manualNtu: result.manualNtu });
      if (form.dataset.at === String(r.at)) endEdit();
      put("labMessage", "Deleted " + r.ntu + " NTU reading.");
    } catch (e) {
      put("labMessage", e.message);
    }
  };
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (save.disabled || !state?.disconnected || !form.reportValidity()) return;
    const ntu = el("labNtu").valueAsNumber;
    const batch = el("labBatch").value.trim();
    const at = form.dataset.at ? Number(form.dataset.at) : null;
    save.disabled = true;
    put("labMessage", at ? "Updating…" : "Saving…");
    try {
      const result = await api("api/manual-ntu", at ? { at, ntu, batch } : { ntu, batch });
      if (state?.disconnected) render({ ...state, manualNtu: result.manualNtu });
      if (ntu === el("labNtu").valueAsNumber) el("labNtu").value = "";
      if (at) endEdit();
      put("labMessage", (at ? "Updated to " : "Saved ") + ntu + " NTU locally.");
    } catch (e) {
      put("labMessage", e.name === "TimeoutError" ? "Check recent samples before retrying." : e.message);
    } finally {
      save.disabled = false;
    }
  };
}
document
  .querySelectorAll("[data-act]")
  .forEach(
    (b) =>
      (b.onclick = () =>
        b.dataset.act === "unreadable"
          ? act("grade", { ntu: "x", batch: el("batch").value })
          : act(b.dataset.act)),
  );
poll();
setInterval(() => {
  if (active && Date.now() - last > 4000) {
    put("notice", "Connection lost · stale readings · check equipment locally");
    document.body.classList.add("stale");
    if (el("stationParts")) {
      el("stationParts").replaceChildren();
      put("componentTime", "Status unavailable · connection lost");
    }
    document
      .querySelectorAll("#panel button")
      .forEach(
        (b) =>
          (b.disabled = !["stop", "pit/stop", "safe"].includes(b.dataset.act)),
      );
  }
  poll();
}, 1000);
