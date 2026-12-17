export function tools(el, api, make, clock) {
  let paused = false;
  let previous = "";
  function ports(s) {
    if (!el("ports")) return;
    el("scan").textContent =
      s.scanError || s.ports.length + " USB serial ports";
    const stamp = JSON.stringify([s.ports, s.disconnected]);
    if (previous === stamp || el("ports").contains(document.activeElement))
      return;
    previous = stamp;
    el("ports").replaceChildren(
      ...s.ports.map((p) => {
        const row = make("div", "", "row device");
        row.append(
          make("strong", p.port),
          make("span", p.description),
          make(
            "b",
            (p.station && p.station !== "Ignore" ? p.station + " · " : "") +
              p.status,
            "tag",
          ),
        );
        if (s.disconnected) {
          const pick = make("select", "", "push");
          pick.setAttribute("aria-label", "Station for " + p.port);
          const roles = ["Auto", "Pit", "Mega", "Mega TFT", "Uno"];
          if (p.gsmCapable) roles.push("GSM");
          roles.push("Ignore");
          for (const label of roles)
            pick.add(new Option(label, label));
          pick.value = p.assignment;
          pick.onchange = async () => {
            const gsm = pick.value === "GSM";
            if (gsm && s.ports.some((other) => other.port !== p.port && other.assignment === "GSM")) {
              pick.value = p.assignment;
              el("feedback").textContent = "Release the existing GSM port first.";
              return;
            }
            if (gsm && !confirm(
              "Is " + p.port + " connected to the GSM modem? Start AT status checks every 15 seconds for SIM, signal and network registration. No SMS will be sent. Choose Ignore to stop."
            )) {
              pick.value = p.assignment;
              return;
            }
            pick.disabled = true;
            try {
              await api("api/usb", { port: p.port, station: pick.value, confirmStatus: gsm });
              el("feedback").textContent = "";
            } catch (e) {
              pick.value = p.assignment;
              el("feedback").textContent = e.message;
            } finally {
              pick.disabled = false;
              pick.blur();
              previous = "";
            }
          };
          row.append(pick);
        }
        return row;
      }),
    );
    if (!s.ports.length)
      el("ports").textContent =
        s.scanError || "No USB serial devices detected.";
  }
  if (el("station")) {
    const query = new URLSearchParams(location.search).get("station");
    for (const option of el("station").options)
      if (option.value.toLowerCase() === query) option.selected = true;
    el("pause").onclick = () => {
      paused = !paused;
      el("pause").textContent = paused ? "Resume display" : "Pause display";
    };
  }
  const dialog = el("sketch");
  let activeSketch = null;
  if (dialog) {
    const form = el("uploadForm");
    const ports = el("uploadPort");
    const phrase = el("uploadPhrase");
    const submit = el("uploadSubmit");
    const note = el("sketchNote");
    const file = el("sourceFile");
    const showFile = () => {
      el("sourceText").textContent = activeSketch.files[file.value];
      el("sourceText").scrollTop = 0;
    };
    file.onchange = showFile;
    dialog.onclose = () => {
      activeSketch = null;
      el("sourceText").textContent = "";
      form.reset();
    };
    const validate = () => {
      submit.disabled = !ports.value || !el("isolated").checked ||
        el("uploadConfirm").value !== phrase.textContent;
    };
    ports.onchange = () => {
      phrase.textContent = ports.value ? "UPLOAD " + activeSketch.key + " " + ports.value : "the phrase shown after selecting a port";
      el("uploadConfirm").value = "";
      el("isolated").checked = false;
      validate();
    };
    form.oninput = validate;
    for (const button of document.querySelectorAll("[data-source], [data-upload]")) {
      button.onclick = async () => {
        const key = button.dataset.source || button.dataset.upload;
        const label = button.closest("article").querySelector("h2").textContent;
        el("sketchTitle").textContent = button.textContent + " · " + label;
        form.hidden = el("sourceView").hidden = true;
        note.textContent = "Reading local sketch…";
        const selection = { key };
        activeSketch = selection;
        dialog.showModal();
        try {
          const data = await api("api/source", {target: key});
          if (activeSketch !== selection) return;
          Object.assign(selection, data);
          if (button.dataset.source) {
            note.textContent = key === "nodemcu" ? "Example configuration only. Private settings are hidden." : "";
            const names = Object.keys(data.files);
            file.replaceChildren(...names.map(name => new Option(name, name)));
            file.value = names.find(name => name.endsWith(".ino"));
            showFile();
            el("sourceView").hidden = false;
          } else if (!data.configured) {
            note.textContent = "Configure station3/pit_node/pit_config.h locally before uploading.";
          } else if (!data.ports.length) {
            note.textContent = "No compatible released port. Set the board to Ignore on Overview, then reopen Upload code.";
          } else {
            note.textContent = "Build and upload the local " + label + " sketch · " + data.revision.slice(0,12);
            ports.replaceChildren(new Option("Choose a port", ""),
              ...data.ports.map(p => new Option(p.name + " · " + p.label, p.name)));
            ports.onchange();
            form.hidden = false;
          }
        } catch (e) {
          if (activeSketch === selection) note.textContent = e.message;
        }
      };
    }
    form.onsubmit = async (event) => {
      event.preventDefault();
      if (submit.disabled || !activeSketch) return;
      const selection = activeSketch;
      const port = selection.ports.find(p => p.name === ports.value);
      submit.disabled = true;
      form.hidden = true;
      note.textContent = "Requesting upload…";
      try {
        await api("api/upload", {target: selection.key, revision: selection.revision,
          port: port.name, id: port.id, isolated: el("isolated").checked,
          confirmation: el("uploadConfirm").value});
        if (activeSketch === selection) dialog.close();
      } catch (e) {
        if (activeSketch === selection) note.textContent = e.message + " Check the board card before retrying.";
      }
    };
  }
  const buttons = [...document.querySelectorAll("[data-build]")];
  for (const b of buttons)
    b.onclick = async () => {
      buttons.forEach((x) => (x.disabled = true));
      try {
        await api("api/builds", { target: b.dataset.build });
        el("buildNote").textContent = "Compile queued";
      } catch (e) {
        el("buildNote").textContent = e.message;
      }
    };
  return async (s) => {
    ports(s);
    if (el("stream") && !paused) {
      const signals = await api("api/signals");
      if (paused) return;
      const matches = signals.filter(
        ([, name, dir]) =>
          (!el("station").value || el("station").value === name) &&
          (!el("direction").value || el("direction").value === dir),
      );
      el("stream").replaceChildren(
        ...matches.map(([at, name, dir, text]) => {
          const li = make("li", "");
          li.append(
            make("time", clock(at)),
            make("strong", name),
            make("b", dir, dir.toLowerCase()),
            make("span", text),
          );
          return li;
        }),
      );
      if (!matches.length)
        el("stream").textContent = "No matching signals in the recent buffer.";
    }
    if (!buttons.length) return;
    if (!s.disconnected) {
      el("buildNote").textContent =
        "Use the read-only USB monitor to compile.";
      return;
    }
    const jobs = await api("api/builds");
    const running = Object.values(jobs).some(
      (job) => ["Compiling", "Uploading"].includes(job.status),
    );
    el("buildNote").textContent = running
      ? "Firmware job running. Keep the board connected and equipment isolated."
      : "";
    for (const b of buttons) {
      const key = b.dataset.build,
        job = jobs[key];
      b.disabled = running;
      el(key + "Status").closest("article").querySelector("[data-upload]").disabled = running;
      el(key + "Status").textContent = job.status;
      el(key + "Info").textContent = job.binary
        ? new Date(job.at * 1000).toLocaleString() +
          " · SHA-256 " +
          job.binary.slice(0, 16) +
          "…"
        : job.reason
          ? job.reason
          : "";
      el(key + "Download").hidden = job.status !== "Passed";
    }
  };
}
