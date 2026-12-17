// Also embedded by the laptop hub. Keep this module browser-native.
export function mountAssistant(ask, page, voice = null) {
  const hasStt = Boolean(voice && typeof voice.stt === "function");
  const hasTts = Boolean(voice && typeof voice.tts === "function");
  const hasVoice = hasStt || hasTts;

  const host = document.createElement("div");
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `
    <style>
      :host{font:14px/1.5 system-ui;color:#182f33}
      *{box-sizing:border-box}
      button,textarea{font:inherit;border:0;border-radius:12px;padding:10px 14px}
      button{background:#08645b;color:white;font-weight:600;cursor:pointer;transition:background .15s,opacity .15s}
      button:disabled{opacity:.55;cursor:wait}
      #open,section{position:fixed;bottom:16px;right:16px;z-index:48;box-shadow:0 8px 36px #142e3730}
      #open{border-radius:30px;padding:10px 16px;font-size:13px}
      section{background:white;border:1px solid #dae6e5;border-radius:20px;width:min(400px,95vw);height:min(620px,86dvh);overflow:hidden}
      section:not([hidden]){display:flex;flex-direction:column}
      header,footer{display:flex;align-items:center;justify-content:space-between;gap:8px}
      header,form{padding:14px 16px}
      header{font-size:16px;border-bottom:1px solid #edf3f2}
      .hdr-actions{display:flex;align-items:center;gap:6px}
      header button,#clear{background:transparent;color:#285653}
      #close{font-size:20px;padding:6px 10px}
      #auto-speak{font-size:12px;padding:6px 10px;border:1px solid #cfe0de;border-radius:20px;background:#f4faf9;color:#1b4d49}
      #auto-speak[aria-pressed="true"]{background:#08645b;color:white;border-color:#08645b}
      #voice-bar{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 14px;background:#eef6f5;border-bottom:1px solid #dae6e5;font-size:12px;color:#1c4744}
      #voice-bar[hidden]{display:none}
      #voice-bar.err{background:#fdf2f2;color:#991b1b;border-color:#f3d2d2}
      #voice-bar.rec{background:#fef2f2;color:#991b1b;border-color:#f5c2c2}
      .rec-dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:#dc2626;margin-right:6px;animation:ml-pulse 1s infinite}
      @keyframes ml-pulse{0%,100%{opacity:1}50%{opacity:.25}}
      #stop-audio{padding:4px 10px;font-size:12px;border-radius:8px;background:#182f33;color:white}
      main{flex:1;overflow:auto;background:#f2f7f6;padding:16px}
      .msg{overflow-wrap:anywhere;background:white;padding:12px;border-radius:14px;margin:0 12px 10px 0}
      .mine{white-space:pre-wrap;background:#d0efe7;margin:0 0 10px 22px}
      .msg p{margin:0 0 8px}
      .msg p:last-child,.msg ul:last-child,.msg ol:last-child,.msg pre:last-child,.msg blockquote:last-child{margin-bottom:0}
      .msg h1,.msg h2,.msg h3,.msg h4{margin:10px 0 6px;font-size:1em;line-height:1.35}
      .msg h1{font-size:1.12em}
      .msg h2{font-size:1.06em}
      .msg h1:first-child,.msg h2:first-child,.msg h3:first-child,.msg h4:first-child{margin-top:0}
      .msg ul,.msg ol{margin:4px 0 8px;padding-left:18px}
      .msg li{margin:3px 0}
      .msg code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.88em;background:#eef4f3;padding:1px 5px;border-radius:5px}
      .msg pre{margin:6px 0 8px;padding:10px;border-radius:10px;background:#eef4f3;overflow-x:auto}
      .msg pre code{background:none;padding:0;font-size:.85em}
      .msg blockquote{margin:6px 0 8px;padding:2px 0 2px 10px;border-left:3px solid #08645b;color:#395255}
      .msg hr{border:0;border-top:1px solid #dae6e5;margin:8px 0}
      .msg a{color:#08645b;font-weight:600;text-decoration:underline}
      .msg-tools{display:flex;justify-content:flex-end;margin-top:8px}
      .speak-btn{padding:4px 9px;font-size:12px;border-radius:8px;background:#eef5f4;color:#08645b;font-weight:600}
      .speak-btn:hover{background:#dceceb}
      .speak-btn.playing{background:#08645b;color:white}
      small{display:block;color:#51676a;font-size:12px}
      textarea{width:100%;resize:none;border:1px solid #bfcdce;margin:10px 0;font-size:16px}
      .foot-right{display:flex;align-items:center;gap:8px}
      #mic{background:#eef5f4;color:#08645b;border:1px solid #cfe0de;padding:10px 13px}
      #mic:hover{background:#dceceb}
      #mic.recording{background:#dc2626;color:white;border-color:#dc2626}
      @media(max-width:767px){#open{bottom:90px;right:10px}section{right:2.5vw;bottom:2dvh}}
      @media print{:host{display:none}}
    </style>
    <button id="open" aria-expanded="false">✦ Ask MineLoop</button>
    <section hidden role="dialog" aria-label="MineLoop assistant">
      <header>
        <strong>MineLoop assistant<small>${hasVoice ? "Gemini · Deepgram Voice · Read only" : "Gemini Flash-Lite · Read only"}</small></strong>
        <div class="hdr-actions">
          ${hasTts ? '<button type="button" id="auto-speak" aria-pressed="false" title="Automatically speak replies using Deepgram TTS">🔊 Auto-speak</button>' : ""}
          <button type="button" id="close" aria-label="Close">×</button>
        </div>
      </header>
      <div id="voice-bar" hidden role="status" aria-live="polite">
        <span id="voice-text"></span>
        <button type="button" id="stop-audio" hidden>⏹ Stop</button>
      </div>
      <main role="log" aria-live="polite"></main>
      <form>
        <small>${hasVoice ? "Google and Deepgram receive this page name, voice audio, and recent chat. Leave out private data. Verify answers before use." : "Google receives this page name and recent chat. Leave out private data. Verify answers before use."}</small>
        <textarea required maxlength="850" rows="2" aria-label="Message" placeholder="${hasStt ? "Ask or tap Mic to speak…" : "Ask about this page…"}"></textarea>
        <footer>
          <button type="button" id="clear">Clear chat</button>
          <div class="foot-right">
            ${hasStt ? '<button type="button" id="mic" aria-label="Start voice input" title="Speak with Deepgram STT">🎙️ Mic</button>' : ""}
            <button type="submit">Send</button>
          </div>
        </footer>
      </form>
    </section>`;

  const get = selector => root.querySelector(selector);
  const open = get("#open"), panel = get("section"), input = get("textarea");
  const log = get("main"), send = get("[type=submit]"), clear = get("#clear");
  const micBtn = get("#mic"), autoSpeakBtn = get("#auto-speak");
  const voiceBar = get("#voice-bar"), voiceText = get("#voice-text"), stopAudioBtn = get("#stop-audio");

  let history = "";
  let autoSpeak = false;
  let busy = false;
  let pendingVoiceSubmit = false;
  let recorder = null;
  let mediaStream = null;
  let recChunks = [];
  let recTimer = null;
  let recSeconds = 0;
  let currentAudio = null;
  let currentAudioUrl = null;
  let activeSpeakBtn = null;

  function setVoiceStatus(text, kind = "", showStop = false) {
    if (!text) {
      voiceBar.hidden = true;
      voiceBar.className = "";
      voiceText.textContent = "";
      stopAudioBtn.hidden = true;
      return;
    }
    voiceBar.hidden = false;
    voiceBar.className = kind;
    voiceText.replaceChildren();
    if (kind === "rec") {
      const dot = document.createElement("span");
      dot.className = "rec-dot";
      voiceText.append(dot);
    }
    voiceText.append(text);
    stopAudioBtn.hidden = !showStop;
  }

  function stopPlayback() {
    if (currentAudio) {
      currentAudio.onended = null;
      currentAudio.onerror = null;
      try { currentAudio.pause(); } catch {}
      currentAudio.removeAttribute("src");
      currentAudio = null;
    }
    if (currentAudioUrl) {
      URL.revokeObjectURL(currentAudioUrl);
      currentAudioUrl = null;
    }
    if (activeSpeakBtn) {
      activeSpeakBtn.classList.remove("playing");
      activeSpeakBtn.textContent = "🔊 Listen";
      activeSpeakBtn = null;
    }
    if (!recorder) setVoiceStatus("");
  }

  function cleanupRecorder() {
    if (recTimer) {
      clearInterval(recTimer);
      recTimer = null;
    }
    if (mediaStream) {
      for (const track of mediaStream.getTracks()) {
        try { track.stop(); } catch {}
      }
      mediaStream = null;
    }
    recorder = null;
    recChunks = [];
    if (micBtn) {
      micBtn.classList.remove("recording");
      micBtn.textContent = "🎙️ Mic";
      micBtn.setAttribute("aria-label", "Start voice input");
    }
  }

  function stripMarkdownForSpeech(text) {
    return String(text ?? "")
      .replace(/```[\s\S]*?```/g, " code snippet omitted ")
      .replace(/`([^`\n]+)`/g, "$1")
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      .replace(/^#{1,6}\s+/gm, "")
      .replace(/[*_~>-]/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 1950);
  }

  async function speakText(rawText, btn = null) {
    if (!hasTts) return;
    const text = stripMarkdownForSpeech(rawText);
    if (!text) return;
    if (btn && activeSpeakBtn === btn) {
      stopPlayback();
      return;
    }
    stopPlayback();
    if (btn) {
      activeSpeakBtn = btn;
      btn.classList.add("playing");
      btn.textContent = "… Loading";
    }
    setVoiceStatus("Synthesizing voice with Deepgram…");
    try {
      const blob = await voice.tts(text);
      if (btn && activeSpeakBtn !== btn) return;
      const url = URL.createObjectURL(blob);
      currentAudioUrl = url;
      const audio = new Audio(url);
      currentAudio = audio;
      if (btn) btn.textContent = "⏹ Stop";
      setVoiceStatus("Speaking reply…", "", true);
      audio.onended = () => stopPlayback();
      audio.onerror = () => {
        stopPlayback();
        setVoiceStatus("Audio playback failed in this browser.", "err");
      };
      await audio.play();
    } catch (error) {
      stopPlayback();
      setVoiceStatus(error.message || "Deepgram TTS unavailable.", "err");
    }
  }

  function renderInline(text) {
    const frag = document.createDocumentFragment();
    const tokenRe = /`([^`\n]+)`|\[([^\]]+)\]\(([^)\s]+)\)|(\*\*\*|___)(?=\S)(.+?)(?<=\S)\4|(\*\*|__)(?=\S)(.+?)(?<=\S)\6|~~(?=\S)(.+?)(?<=\S)~~|(\*|_)(?=\S)(.+?)(?<=\S)\9/g;
    let lastIndex = 0;
    for (const match of text.matchAll(tokenRe)) {
      const idx = match.index;
      // Avoid italicizing snake_case identifiers like lot_id_1
      if (match[9] === "_" && ((idx > 0 && /\w/.test(text[idx - 1])) || (idx + match[0].length < text.length && /\w/.test(text[idx + match[0].length])))) {
        continue;
      }
      if (idx > lastIndex) frag.append(text.slice(lastIndex, idx));
      if (match[1] !== undefined) {
        const code = document.createElement("code");
        code.textContent = match[1];
        frag.append(code);
      } else if (match[2] !== undefined) {
        const url = match[3];
        if (/^(https?:\/\/|\/)/i.test(url)) {
          const link = document.createElement("a");
          link.href = url;
          if (/^https?:/i.test(url)) {
            link.target = "_blank";
            link.rel = "noopener noreferrer";
          }
          link.append(renderInline(match[2]));
          frag.append(link);
        } else {
          frag.append(match[0]);
        }
      } else if (match[4] !== undefined) {
        const strong = document.createElement("strong");
        const em = document.createElement("em");
        em.append(renderInline(match[5]));
        strong.append(em);
        frag.append(strong);
      } else if (match[6] !== undefined) {
        const strong = document.createElement("strong");
        strong.append(renderInline(match[7]));
        frag.append(strong);
      } else if (match[8] !== undefined) {
        const del = document.createElement("del");
        del.append(renderInline(match[8]));
        frag.append(del);
      } else if (match[9] !== undefined) {
        const em = document.createElement("em");
        em.append(renderInline(match[10]));
        frag.append(em);
      }
      lastIndex = idx + match[0].length;
    }
    if (lastIndex < text.length) frag.append(text.slice(lastIndex));
    return frag;
  }

  function renderMarkdown(text, depth = 0) {
    const frag = document.createDocumentFragment();
    const lines = String(text ?? "").replace(/\r\n?/g, "\n").split("\n");
    const isBlockStart = line => /^(?:```|#{1,4}\s|>\s?|\s*[-*+]\s+|\s*\d+[.)]\s+|(?:---+|\*\*\*+|___+)\s*$)/.test(line);
    for (let i = 0; i < lines.length; ) {
      const line = lines[i];
      if (!line.trim()) { i++; continue; }
      if (/^```/.test(line)) {
        const codeLines = [];
        for (i++; i < lines.length && !/^```\s*$/.test(lines[i]); i++) codeLines.push(lines[i]);
        if (i < lines.length) i++;
        const pre = document.createElement("pre");
        const code = document.createElement("code");
        code.textContent = codeLines.join("\n");
        pre.append(code);
        frag.append(pre);
        continue;
      }
      if (/^(?:---+|\*\*\*+|___+)\s*$/.test(line)) {
        frag.append(document.createElement("hr"));
        i++;
        continue;
      }
      const heading = line.match(/^(#{1,4})\s+(.+)$/);
      if (heading) {
        const h = document.createElement("h" + heading[1].length);
        h.append(renderInline(heading[2].trim()));
        frag.append(h);
        i++;
        continue;
      }
      if (/^>\s?/.test(line) && depth < 4) {
        const quoteLines = [];
        for (; i < lines.length && /^>\s?/.test(lines[i]); i++) quoteLines.push(lines[i].replace(/^>\s?/, ""));
        const bq = document.createElement("blockquote");
        bq.append(renderMarkdown(quoteLines.join("\n"), depth + 1));
        frag.append(bq);
        continue;
      }
      if (/^\s*[-*+]\s+/.test(line)) {
        const ul = document.createElement("ul");
        for (; i < lines.length && /^\s*[-*+]\s+/.test(lines[i]); i++) {
          const li = document.createElement("li");
          li.append(renderInline(lines[i].replace(/^\s*[-*+]\s+/, "")));
          ul.append(li);
        }
        frag.append(ul);
        continue;
      }
      if (/^\s*\d+[.)]\s+/.test(line)) {
        const ol = document.createElement("ol");
        for (; i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i]); i++) {
          const li = document.createElement("li");
          li.append(renderInline(lines[i].replace(/^\s*\d+[.)]\s+/, "")));
          ol.append(li);
        }
        frag.append(ol);
        continue;
      }
      const paraLines = [];
      for (; i < lines.length && lines[i].trim() && !isBlockStart(lines[i]); i++) paraLines.push(lines[i]);
      const p = document.createElement("p");
      paraLines.forEach((paraLine, idx) => {
        if (idx > 0) p.append(document.createElement("br"));
        p.append(renderInline(paraLine));
      });
      frag.append(p);
    }
    return frag;
  }

  function attachSpeakButton(node, text) {
    if (!hasTts || !text) return null;
    const tools = document.createElement("div");
    tools.className = "msg-tools";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "speak-btn";
    btn.textContent = "🔊 Listen";
    btn.onclick = () => speakText(text, btn);
    tools.append(btn);
    node.append(tools);
    return btn;
  }

  function bubble(text, mine = false, speakable = false) {
    const node = document.createElement("div");
    node.className = mine ? "msg mine" : "msg";
    if (mine) node.textContent = text;
    else {
      node.append(renderMarkdown(text));
      if (speakable) attachSpeakButton(node, text);
    }
    log.append(node);
    log.scrollTop = log.scrollHeight;
    return node;
  }

  function setControlsDisabled(disabled) {
    busy = disabled;
    send.disabled = disabled;
    clear.disabled = disabled;
    if (micBtn) micBtn.disabled = disabled;
  }

  async function submitQuestion(question, fromVoice = false) {
    const trimmed = question.trim();
    if (!trimmed || busy) return;
    const spokenTurn = fromVoice || pendingVoiceSubmit;
    pendingVoiceSubmit = false;
    stopPlayback();
    input.value = "";
    setControlsDisabled(true);
    bubble(trimmed, true);
    const reply = bubble("Thinking…");
    try {
      const message = "Page: " + page + "\n" + history + "User: " + trimmed;
      const { answer } = await ask(message);
      reply.replaceChildren(renderMarkdown(answer));
      const speakBtn = attachSpeakButton(reply, answer);
      history = (history + "User: " + trimmed + "\nAssistant: " + answer + "\n").slice(-1700);
      if (hasTts && (spokenTurn || autoSpeak)) {
        speakText(answer, speakBtn);
      }
    } catch (error) {
      reply.textContent = error.message || "Unable to connect. Try again.";
      if (!input.value) {
        input.value = trimmed;
        pendingVoiceSubmit = spokenTurn;
      }
    } finally {
      setControlsDisabled(false);
      log.scrollTop = log.scrollHeight;
    }
  }

  function pickAudioMime() {
    if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
      return "";
    }
    const candidates = [
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/ogg;codecs=opus",
      "audio/mp4",
    ];
    return candidates.find(type => MediaRecorder.isTypeSupported(type)) || "";
  }

  async function toggleMic() {
    if (!hasStt || busy) return;
    if (recorder && recorder.state === "recording") {
      recorder.stop();
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
      setVoiceStatus("Microphone recording is not supported in this browser.", "err");
      return;
    }
    stopPlayback();
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = pickAudioMime();
      recorder = mimeType ? new MediaRecorder(mediaStream, { mimeType }) : new MediaRecorder(mediaStream);
      recChunks = [];
      recSeconds = 0;

      recorder.ondataavailable = event => {
        if (event.data && event.data.size > 0) recChunks.push(event.data);
      };

      recorder.onstop = async () => {
        const type = recorder?.mimeType || mimeType || "audio/webm";
        const blob = new Blob(recChunks, { type });
        cleanupRecorder();
        if (!blob.size) {
          setVoiceStatus("No audio captured. Try again.", "err");
          return;
        }
        setControlsDisabled(true);
        setVoiceStatus("Transcribing with Deepgram…");
        try {
          const result = await voice.stt(blob);
          const transcript = String(result?.transcript ?? "").trim();
          if (!transcript) {
            setVoiceStatus("Didn't catch any speech. Try speaking closer to the mic.", "err");
            setControlsDisabled(false);
            return;
          }
          const existing = input.value.trim();
          const combined = existing ? existing + " " + transcript : transcript;
          const maxLen = input.maxLength > 0 ? input.maxLength : 850;
          input.value = combined.slice(0, maxLen);
          pendingVoiceSubmit = true;
          setControlsDisabled(false);
          setVoiceStatus("Transcript added — edit or press Send.");
          input.focus();
          input.setSelectionRange(input.value.length, input.value.length);
        } catch (error) {
          setControlsDisabled(false);
          setVoiceStatus(error.message || "Deepgram STT unavailable.", "err");
        }
      };

      recorder.start();
      micBtn.classList.add("recording");
      micBtn.textContent = "⏹ Stop";
      micBtn.setAttribute("aria-label", "Stop voice recording");
      const updateTimer = () => {
        const mins = Math.floor(recSeconds / 60);
        const secs = String(recSeconds % 60).padStart(2, "0");
        setVoiceStatus(`Recording ${mins}:${secs} — click Stop to transcribe`, "rec");
      };
      updateTimer();
      recTimer = setInterval(() => {
        recSeconds += 1;
        updateTimer();
        if (recSeconds >= 60 && recorder && recorder.state === "recording") {
          recorder.stop();
        }
      }, 1000);
    } catch (error) {
      cleanupRecorder();
      setVoiceStatus(error?.name === "NotAllowedError" ? "Microphone permission denied." : "Unable to access microphone.", "err");
    }
  }

  if (autoSpeakBtn) {
    autoSpeakBtn.onclick = () => {
      autoSpeak = !autoSpeak;
      autoSpeakBtn.setAttribute("aria-pressed", String(autoSpeak));
      autoSpeakBtn.textContent = autoSpeak ? "🔊 Auto-speak: On" : "🔊 Auto-speak";
      if (!autoSpeak) stopPlayback();
    };
  }
  if (micBtn) micBtn.onclick = () => toggleMic();
  stopAudioBtn.onclick = () => stopPlayback();

  clear.onclick = () => {
    stopPlayback();
    if (recorder && recorder.state === "recording") recorder.stop();
    pendingVoiceSubmit = false;
    setVoiceStatus("");
    history = "";
    log.replaceChildren();
    bubble(
      "You’re on " + page + ". What would you like help with? " +
      (hasStt ? "Type a question or tap Mic to talk. " : "") +
      "I can explain workflows, but I can’t see live data or make changes.",
      false,
      false
    );
  };
  clear.click();

  function toggle(show) {
    panel.hidden = !show;
    open.hidden = show;
    open.setAttribute("aria-expanded", String(show));
    if (!show) {
      stopPlayback();
      if (recorder && recorder.state === "recording") {
        recorder.onstop = () => cleanupRecorder();
        recorder.stop();
      }
    }
    (show ? input : open).focus();
  }
  open.onclick = () => toggle(true);
  get("#close").onclick = () => toggle(false);
  root.addEventListener("keydown", event => {
    if (event.key === "Escape") toggle(false);
  });
  input.oninput = () => {
    if (!input.value.trim()) pendingVoiceSubmit = false;
  };
  input.onkeydown = event => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      get("form").requestSubmit();
    }
  };
  get("form").onsubmit = async event => {
    event.preventDefault();
    await submitQuestion(input.value, false);
  };
  document.body.append(host);
  return () => {
    stopPlayback();
    if (recorder && recorder.state === "recording") {
      recorder.onstop = () => cleanupRecorder();
      try { recorder.stop(); } catch {}
    } else {
      cleanupRecorder();
    }
    host.remove();
  };
}
