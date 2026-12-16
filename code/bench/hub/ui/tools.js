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
          for (const label of ["Auto", "Pit", "Mega", "Uno", "Ignore"])
            pick.add(new Option(label, label));
          pick.value = p.assignment;
          pick.onchange = async () => {
            pick.disabled = true;
            try {
              await api("api/usb", { port: p.port, station: pick.value });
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
    if (el("stationStream")) {
      const name = document.body.dataset.page;
      const rows = (await api("api/signals"))
        .filter((row) => row[1].toLowerCase() === name)
        .slice(0, 8);
      el("stationStream").replaceChildren(
        ...rows.map(([at, , dir, text]) =>
          make("li", clock(at) + " · " + dir + " · " + text),
        ),
      );
      if (!rows.length)
        el("stationStream").textContent = "No signals received.";
    }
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
      (job) => job.status === "Compiling",
    );
    el("buildNote").textContent = running
      ? "Compiler running. You can leave this page."
      : "";
    for (const b of buttons) {
      const key = b.dataset.build,
        job = jobs[key];
      b.disabled = running;
      el(key + "Status").textContent = job.status;
      el(key + "Info").textContent = job.binary
        ? new Date(job.at * 1000).toLocaleString() +
          " · SHA-256 " +
          job.binary.slice(0, 16) +
          "…"
        : job.reason
          ? job.reason + " · Check the hub terminal."
          : "";
      el(key + "Download").hidden = job.status !== "Passed";
    }
  };
}
