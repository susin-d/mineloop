export function tools(el, api, make, clock) {
  let paused = false;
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
        "Use the disconnected laptop console to compile.";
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
