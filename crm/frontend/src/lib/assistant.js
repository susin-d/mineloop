// Also embedded by the laptop hub. Keep this module browser-native.
export function mountAssistant(ask, page) {
  const host = document.createElement("div");
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `
    <style>
      :host{font:14px/1.5 system-ui;color:#182f33}
      *{box-sizing:border-box}
      button,textarea{font:inherit;border:0;border-radius:12px;padding:10px 14px}
      button{background:#08645b;color:white;font-weight:600;cursor:pointer}
      button:disabled{opacity:.55;cursor:wait}
      #open,section{position:fixed;bottom:22px;right:18px;z-index:48;box-shadow:0 8px 36px #142e3730}
      #open{border-radius:30px;padding:12px 18px}
      section{background:white;border:1px solid #dae6e5;border-radius:20px;width:min(385px,95vw);height:min(590px,85dvh);overflow:hidden}
      section:not([hidden]){display:flex;flex-direction:column}
      header,footer{display:flex;align-items:center;justify-content:space-between}
      header,form{padding:14px 16px}
      header{font-size:16px}
      header button,#clear{background:transparent;color:#285653}
      header button{font-size:20px}
      main{flex:1;overflow:auto;background:#f2f7f6;padding:16px}
      p{white-space:pre-wrap;overflow-wrap:anywhere;background:white;padding:12px;border-radius:14px;margin:0 12px 10px 0}
      .mine{background:#d0efe7;margin:0 0 10px 22px}
      small{display:block;color:#51676a;font-size:12px}
      textarea{width:100%;resize:none;border:1px solid #bfcdce;margin:10px 0;font-size:16px}
      @media(max-width:767px){#open{bottom:90px;right:10px}section{right:2.5vw;bottom:2dvh}}
      @media print{:host{display:none}}
    </style>
    <button id="open" aria-expanded="false">✦ Ask MineLoop</button>
    <section hidden role="dialog" aria-label="MineLoop assistant">
      <header><strong>MineLoop assistant<small>Gemini Flash-Lite · Read only</small></strong>
      <button aria-label="Close">×</button></header>
      <main role="log" aria-live="polite"></main>
      <form>
        <small>Google receives this page name and recent chat. Leave out private data. Verify answers before use.</small>
        <textarea required maxlength="850" rows="2" aria-label="Message" placeholder="Ask about this page…"></textarea>
        <footer><button type="button" id="clear">Clear chat</button><button type="submit">Send</button></footer>
      </form>
    </section>`;
  const get = selector => root.querySelector(selector);
  const open = get("#open"), panel = get("section"), input = get("textarea");
  const log = get("main"), send = get("[type=submit]"), clear = get("#clear");
  let history = "";
  function bubble(text, mine = false) {
    const node = document.createElement("p");
    node.textContent = text;
    if (mine) node.className = "mine";
    log.append(node);
    log.scrollTop = log.scrollHeight;
    return node;
  }
  clear.onclick = () => {
    history = "";
    log.replaceChildren();
    bubble("You’re on " + page + ". What would you like help with? I can explain workflows, but I can’t see live data or make changes.");
  };
  clear.click();
  function toggle(show) {
    panel.hidden = !show;
    open.hidden = show;
    open.setAttribute("aria-expanded", String(show));
    (show ? input : open).focus();
  }
  open.onclick = () => toggle(true);
  get("header button").onclick = () => toggle(false);
  root.addEventListener("keydown", event => {
    if (event.key === "Escape") toggle(false);
  });
  input.onkeydown = event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      get("form").requestSubmit();
    }
  };
  get("form").onsubmit = async event => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question || send.disabled) return;
    input.value = "";
    send.disabled = clear.disabled = true;
    bubble(question, true);
    const reply = bubble("Thinking…");
    try {
      const message = "Page: " + page + "\n" + history + "User: " + question;
      const { answer } = await ask(message);
      reply.textContent = answer;
      history = (history + "User: " + question + "\nAssistant: " + answer + "\n").slice(-1700);
    } catch (error) {
      reply.textContent = error.message || "Unable to connect. Try again.";
      if (!input.value) input.value = question;
    } finally {
      send.disabled = clear.disabled = false;
      log.scrollTop = log.scrollHeight;
    }
  };
  document.body.append(host);
  return () => host.remove();
}
