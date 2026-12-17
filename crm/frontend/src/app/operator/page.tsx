"use client";
import Image from "next/image";
import { useCallback, useState, useRef, useEffect } from "react";
import {
  Mic,
  ScanLine,
  FlaskConical,
  Layers,
  Truck,
  Undo2,
  RefreshCw,
} from "lucide-react";
import { crmApi as api, apiFetch } from "@/lib/api";
import type { Site, BlockLot, Batch, Buyer, ProductLine } from "@/lib/types";
import { parse, sequence } from "./commands";
import { camera, jpeg, recognize, speak } from "./media";
import "./operator.css";

type Load = {
  block_id: string;
  buyer_id: string;
  due: string;
  lot_code: string;
  organization_name: string;
};
type Reading = { id: string; cube: number; kind: string; value: string };
type Draft = {
  label: string;
  run: (photo?: string) => Promise<unknown>;
  photo?: boolean;
  automatic?: boolean;
};
const statusTa = {
  Pressed: "அழுத்தியது",
  Curing: "பதப்படுத்தல்",
  PendingTest: "சோதனை",
  Held: "நிறுத்தப்பட்டது",
  Released: "விடுவிக்கப்பட்டது",
  Dispatched: "அனுப்பியது",
};
const classes = ["Landscaping", "Masonry_IS2185", "Paver_IS15658"];
export default function Operator() {
  const [sites, setSites] = useState<Site[]>([]),
    [site, setSite] = useState(""),
    [ta, setTa] = useState(false);
  const [error, setError] = useState(false);
  useEffect(() => {
    setTa(localStorage.getItem("operatorLang") === "ta");
    api
      .listSites()
      .then((s) => {
        setSites(s);
        setSite(s.length === 1 ? s[0].id : "");
      })
      .catch(() => {
        setError(true);
      });
  }, []);
  return (
    <main id="main-content" className="op" lang={ta ? "ta" : "en"}>
      <header>
        <strong>MineLoop</strong>
        <button
          className="language"
          onClick={() => {
            localStorage.setItem("operatorLang", ta ? "en" : "ta");
            setTa(!ta);
          }}
        >
          {ta ? "English" : "தமிழ்"}
        </button>
      </header>
      {error ? (
        <a href="/login?next=/operator">{ta ? "உள்நுழை" : "Sign in again"}</a>
      ) : site ? (
        <Workspace
          key={site}
          site={site}
          name={sites.find((s) => s.id === site)!.name}
          ta={ta}
          change={sites.length > 1 ? () => setSite("") : undefined}
        />
      ) : (
        <>
          {sites.map((s) => (
            <button key={s.id} onClick={() => setSite(s.id)}>
              {s.name}
            </button>
          ))}
          {!sites.length &&
            (ta ? "தளம் கிடைக்கவில்லை" : "Waiting for site access")}
        </>
      )}
    </main>
  );
}

function Workspace({
  site,
  name,
  ta,
  change,
}: {
  site: string;
  name: string;
  ta: boolean;
  change?: () => void;
}) {
  const t = (en: string, tm: string) => (ta ? tm : en),
    lang = ta ? "ta-IN" : "en-IN";
  const [tab, setTab] = useState(0),
    [lots, setLots] = useState<BlockLot[]>([]),
    [id, setLotId] = useState("");
  const [lines, setLines] = useState<ProductLine[]>([]),
    [batches, setBatches] = useState<Batch[]>([]),
    [buyers, setBuyers] = useState<Buyer[]>([]),
    [loads, setLoads] = useState<Load[]>([]);
  const [batch, batchSet] = useState(""),
    [line, lineSet] = useState(""),
    [qty, qtySet] = useState("");
  const [buyer, buyerSet] = useState(""),
    [delay, delaySet] = useState(0);
  const [cube, setCube] = useState("1"),
    [kind, setKind] = useState("strength"),
    [value, setValue] = useState(""),
    [product, setProduct] = useState("");
  const [readings, setReadings] = useState<Reading[]>([]),
    [selected, setSelected] = useState("");
  const [msg, setMessage] = useState(""),
    [draft, setDraft] = useState<Draft>(),
    [seconds, setSeconds] = useState(0),
    [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false),
    [preview, setPreview] = useState(""),
    [activeCam, setActiveCam] = useState(false);
  const video = useRef<HTMLVideoElement>(null),
    abort = useRef<AbortController | null>(null);
  const saving = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined),
    mic = useRef<(() => void) | undefined>(undefined);
  const current = useRef<Draft | undefined>(undefined),
    version = useRef(0);
  const root = "/api/v1/sites/" + site;
  const path = (lot: BlockLot) => root + "/blocks/" + lot.id;
  const post = (url: string, data: unknown) =>
    apiFetch(url, { method: "POST", body: JSON.stringify(data) });
  const lot = lots.find((l) => l.id === id);
  const visible = lots.filter((l) =>
    tab === 0
      ? l.status === "PendingTest"
      : tab === 1
        ? l.status !== "Dispatched"
        : l.status === "Released" && !loads.some((q) => q.block_id === l.id),
  );
  const status = (l: BlockLot) =>
    ta ? statusTa[l.status] : l.status === "PendingTest" ? "Testing" : l.status;
  const failed = t(
    "Check access and connection. Refresh before retrying.",
    "அனுமதி, இணையத்தைச் சரிபார்த்து புதுப்பிக்கவும்.",
  );
  function say(s: string) {
    setMessage(s);
    speak(s, lang);
  }
  const refresh = useCallback(async () => {
    const v = ++version.current;
    try {
      const [l, p, b, y, q] = await Promise.all([
        apiFetch<BlockLot[]>(root + "/operator-lots"),
        api.listProductLines(site),
        api.listBatches(site),
        api.listBuyers(site),
        apiFetch<Load[]>(root + "/loads"),
      ]);
      if (v !== version.current) return;
      setLots(l);
      setLines(p.filter((x) => x.active));
      setBatches(b);
      setBuyers(y);
      setLoads(q);
    } catch {
      setMessage("request-failed");
    }
  }, [root, site]);
  useEffect(() => {
    void refresh();
    return () => {
      current.current = undefined;
      clearTimeout(timer.current);
      mic.current?.();
      abort.current?.abort();
      window.speechSynthesis?.cancel();
    };
  }, [refresh]);
  useEffect(() => {
    setReadings([]);
    setSelected("");
    setProduct("");
    if (!current.current) {
      setValue("");
      setPreview("");
      setCube("1");
    }
    let live = true;
    if (tab === 0 && lot)
      apiFetch<Reading[]>(root + "/blocks/" + lot.id + "/readings")
        .then((r) => {
          if (live) setReadings(r);
        })
        .catch(() => {
          if (live) setMessage("request-failed");
        });
    return () => {
      live = false;
    };
  }, [lot, tab, root]);
  function stop() {
    mic.current?.();
    setListening(false);
    window.speechSynthesis?.cancel();
  }
  function cancel() {
    saving.current = false;
    stop();
    abort.current?.abort();
    setActiveCam(false);
    clearTimeout(timer.current);
    setSeconds(0);
    current.current = undefined;
    setDraft(undefined);
    setBusy(false);
    say(t("Cancelled", "ரத்து செய்யப்பட்டது"));
  }
  function ask(d: Draft) {
    saving.current = false;
    stop();
    current.current = d;
    setDraft(d);
    setMessage("");
    speak(d.label + t(". Save?", ". சேமிக்கவா?"), lang, () => {
      if (current.current === d && !saving.current) listen(d);
    });
  }
  async function save(d: Draft) {
    if (current.current !== d || saving.current) return;
    saving.current = true;
    stop();
    setBusy(true);
    let photo = d.automatic ? "" : preview;
    if (d.photo && !photo) {
      const a = new AbortController();
      abort.current = a;
      setActiveCam(true);
      try {
        photo = await camera(video.current!, false, a.signal);
        setPreview(photo);
      } catch {
        if (!a.signal.aborted) {
          cancel();
          say(
            t(
              "Photo needed. Attach a display photo.",
              "படம் தேவை. கருவிப் படத்தை இணைக்கவும்.",
            ),
          );
        }
        return;
      } finally {
        setActiveCam(false);
      }
    }
    if (current.current !== d) return;
    setBusy(false);
    setSeconds(10);
    const until = Date.now() + 10000;
    function tick() {
      if (current.current !== d) return;
      const left = Math.ceil((until - Date.now()) / 1000);
      if (left > 0) {
        setSeconds(left);
        timer.current = setTimeout(tick, Math.min(1000, until - Date.now()));
        return;
      }
      current.current = undefined;
      setSeconds(0);
      setBusy(true);
      timer.current = undefined;
      d.run(photo)
        .then(() => {
          setLotId("");
          setPreview("");
          setValue("");
          qtySet("");
          setDraft(undefined);
          say(t("Saved. ", "சேமிக்கப்பட்டது. ") + d.label);
          return refresh();
        })
        .catch(() => {
          setDraft(undefined);
          say(failed);
        })
        .finally(() => setBusy(false));
    }
    tick();
  }
  function measurement(
    l: BlockLot,
    c: number,
    k: string,
    v: string,
    automatic = false,
  ) {
    if (
      !Number.isInteger(c) ||
      c < 1 ||
      c > 9999 ||
      !/^\d{1,5}(\.\d{1,3})?$/.test(v) ||
      +v <= 0
    )
      return say(t("Check cube and value", "கனசதுரம் மற்றும் மதிப்பை சரிபார்க்கவும்"));
    const strength = k === "strength";
    ask({
      label:
        l.lot_code +
        t(", cube ", ", கியூப் ") +
        c +
        ", " +
        v +
        (strength ? t(" megapascals", " மெகாபாஸ்கல்") : t(" kilograms", " கிலோ")),
      photo: strength,
      automatic,
      run: (photo) =>
        post(path(l) + "/readings", {
          cube: c,
          kind: k,
          value: v,
          photo: strength ? photo : null,
        }),
    });
  }
  function decide(l: BlockLot, pass: boolean) {
    const r = l.id === id ? readings.find((x) => x.id === selected) : undefined;
    if (pass && (!r || !product)) {
      setLotId(l.id);
      return say(
        t("Choose strength and class", "வலிமை மற்றும் வகையைத் தேர்வு செய்க"),
      );
    }
    ask({
      label:
        l.lot_code +
        (pass
          ? t(" Pass and release ", " தேர்ச்சி, விடுவி ") + product
          : t(" Fail and hold", " தோல்வி, நிறுத்து")) +
        (r ? t(" cube ", " கியூப் ") + r.cube + ", " + r.value + " MPa" : ""),
      run: () =>
        post(path(l) + "/decision", {
          reading: r?.id,
          outcome: pass ? "Pass" : "Fail",
          product: pass ? product : null,
        }),
    });
  }

  function due(q: Load) {
    return (
      q.lot_code +
      ", " +
      q.organization_name +
      ", " +
      new Date(q.due).toLocaleString(lang, {
        dateStyle: "short",
        timeStyle: "short",
      })
    );
  }
  async function command(text: string, d?: Draft) {
    const p = parse(text);
    if (p?.action === "cancel" || p?.action === "undo") return cancel();
    if (d) {
      if (current.current === d && p?.action === "save") return save(d);
      return say(t("Say save or cancel", "சேமி அல்லது ரத்து என்று சொல்லவும்"));
    }
    if (p?.action === "next order") {
      const [q] = await apiFetch<Load[]>(root + "/loads");
      return say(q ? due(q) : t("No pending loads", "நிலுவை இல்லை"));
    }
    if (p?.action === "bag") {
      const row = await apiFetch<{
        event_time: string;
        weight_kg: number;
        hours_to_ready: number | null;
      } | null>(root + "/bags/" + p.bag);
      if (!row)
        return say(t("Bag reading unavailable", "பை அளவீடு கிடைக்கவில்லை"));
      return say(
        t("Bag ", "பை ") +
          p.bag +
          ", " +
          new Date(row.event_time).toLocaleString(lang) +
          ", " +
          row.weight_kg +
          t(" kilograms. Hours to ready, ", " கிலோ. தயாராக மீதமுள்ள மணி நேரம், ") +
          (row.hours_to_ready ?? t("unknown", "தெரியவில்லை")),
      );
    }
    if (tab === 1 && p?.action === "blocks" && p.value) {
      qtySet(p.value);
      return say(p.value + t(" blocks", " கற்கள்"));
    }
    if (!p?.lot || tab !== 0)
      return say(
        t(
          "Try a lab command or use the buttons",
          "ஆய்வகக் கட்டளை அல்லது பொத்தானைப் பயன்படுத்தவும்",
        ),
      );
    const matches = visible.filter((l) => sequence(l.lot_code) === p.lot);
    const l =
      lot && matches.includes(lot)
        ? lot
        : matches.length === 1 && !lot
          ? matches[0]
          : undefined;
    if (!l)
      return say(
        t("Scan or select the exact lot", "சரியான தொகுதியைத் தேர்வு செய்யவும்"),
      );
    setLotId(l.id);
    if (p.cube && p.value) {
      setCube(String(p.cube));
      setKind(p.action);
      setValue(p.value);
      setPreview("");
      measurement(l, p.cube, p.action, p.value, true);
    } else decide(l, p.action === "released");
  }
  function listen(d?: Draft) {
    stop();
    setListening(true);
    setMessage("");
    mic.current = recognize(
      lang,
      (s) => {
        setListening(false);
        command(s, d).catch(() => say(failed));
      },
      () => {
        setListening(false);
        setMessage(
          t(
            "No speech heard. Check internet and microphone, or tap a button.",
            "குரல் கேட்கவில்லை. இணையம், ஒலிவாங்கியைச் சரிபார்க்கவும்.",
          ),
        );
      },
    );
  }
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (
        e.repeat ||
        busy ||
        activeCam ||
        seconds ||
        (["INPUT", "SELECT"].includes((e.target as Element)?.tagName) &&
          e.key === "Enter")
      )
        return;
      if (["Enter", "Camera", "AudioVolumeUp", "F9"].includes(e.key)) {
        e.preventDefault();
        listen(draft);
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  async function scan() {
    stop();
    setActiveCam(true);
    const a = new AbortController();
    abort.current = a;
    try {
      const token = await camera(video.current!, true, a.signal);
      const l = visible.find((x) => x.qr_token === token);
      if (l) {
        setLotId(l.id);
        say(l.lot_code);
      } else
        say(
          t("Lot unavailable for this job", "இந்தப் பணிக்கு தொகுதி கிடைக்கவில்லை"),
        );
    } catch {
      if (!a.signal.aborted)
        say(
          t(
            "Check camera or select a lot",
            "கேமராவைச் சரிபார்க்கவும் அல்லது தொகுதியைத் தேர்வு செய்யவும்",
          ),
        );
    } finally {
      setActiveCam(false);
    }
  }
  const locked = !!draft || activeCam || busy || listening;
  const strength = kind === "strength";
  const cancelText = t("Cancel", "ரத்து");
  return (
    <>
      <div className="row">
        <button disabled={locked || !change} onClick={change}>
          {name}
        </button>
        <button
          disabled={locked}
          aria-label={t("Refresh", "புதுப்பி")}
          onClick={() => {
            setMessage("");
            void refresh();
          }}
        >
          <RefreshCw size={20} />
        </button>
      </div>
      <nav>
        {[FlaskConical, Layers, Truck].map((Icon, i) => (
          <button
            disabled={locked}
            key={i}
            aria-pressed={tab === i}
            onClick={() => {
              stop();
              setTab(i);
              setLotId("");
              setMessage("");
            }}
          >
            <Icon />
            {
              [t("Lab", "ஆய்வகம்"), t("Yard", "முற்றம்"), t("Dispatch", "அனுப்பு")][
                i
              ]
            }
          </button>
        ))}
      </nav>
      <video muted playsInline hidden={!activeCam} ref={video} />
      {activeCam && <button onClick={cancel}>{cancelText}</button>}
      {!activeCam && !seconds && !busy && (
        <div className="row">
          <button
            className="primary"
            onClick={() => (listening ? stop() : listen(draft))}
          >
            <Mic />
            {listening ? t("Listening…", "கேட்கிறது…") : t("Speak", "பேசு")}
          </button>
          {!draft && (
            <button disabled={listening} onClick={scan}>
              <ScanLine />
              {t("Scan QR", "QR படி")}
            </button>
          )}
        </div>
      )}
      <div role="status">{msg === "request-failed" ? failed : msg}</div>
      {draft && (
        <section>
          <h2>{draft.label}</h2>
          {draft.photo && preview && (
            <Image
              unoptimized
              width={1440}
              height={1080}
              src={"data:image/jpeg;base64," + preview}
              alt={t("Display", "கருவித் திரை")}
            />
          )}
          {seconds ? (
            <button className="undo" onClick={cancel}>
              <Undo2 />
              {t("Undo", "திரும்பப் பெறு")} · {seconds}
            </button>
          ) : busy ? (
            <p>{t("Saving…", "சேமிக்கிறது…")}</p>
          ) : (
            <>
              <h2>{t("Save?", "சேமிக்கவா?")}</h2>
              <div className="row">
                <button onClick={cancel}>{cancelText}</button>
                <button className="primary" onClick={() => save(draft)}>
                  {t("Save", "சேமி")}
                </button>
              </div>
            </>
          )}
        </section>
      )}
      {!locked && (
        <>
          <small>
            {
              [
                t(
                  "Say “Lot 3 cube 2 strength eighteen point five”",
                  "“தொகுதி 3 கியூப் 2 வலிமை 18.5” என்று சொல்லவும்",
                ),
                t(
                  "Say “Blocks twenty” or “Bag 2 status”",
                  "“கற்கள் 20” அல்லது “பை 2 நிலை” என்று சொல்லவும்",
                ),
                t("Say “Next order”", "“அடுத்த ஆர்டர்” என்று சொல்லவும்"),
              ][tab]
            }
          </small>
          {tab === 2 && (
            <section>
              <h2>{t("Ready to send", "அனுப்பத் தயார்")}</h2>
              {loads.length === 0 && t("No pending loads", "நிலுவை இல்லை")}
              {loads.map((q) => (
                <button
                  key={q.block_id}
                  onClick={() =>
                    ask({
                      label: t("Dispatch ", "அனுப்பு ") + due(q),
                      run: () =>
                        api.createOrder(site, {
                          block_ids: [q.block_id],
                          buyer_id: q.buyer_id,
                        }),
                    })
                  }
                >
                  {due(q)} · {t("Send", "அனுப்பு")}
                </button>
              ))}
            </section>
          )}
          <h2>{t("Select lot", "தொகுதியைத் தேர்வு செய்க")}</h2>
          <div className="lots">
            {visible.map((l) => (
              <button
                key={l.id}
                aria-pressed={id === l.id}
                onClick={() => {
                  setLotId(l.id);
                  setMessage("");
                }}
              >
                {l.lot_code}
                <span data-stage={l.status}>{status(l)}</span>
              </button>
            ))}
            {!visible.length && t("No eligible lots", "தகுந்த தொகுதிகள் இல்லை")}
          </div>
          {tab === 0 && lot && (
            <section>
              <h2>{lot.lot_code}</h2>
              <div className="row">
                {["strength", "weight"].map((k, i) => (
                  <button
                    key={k}
                    aria-pressed={kind === k}
                    onClick={() => {
                      setKind(k);
                      setValue("");
                      setPreview("");
                    }}
                  >
                    {i ? t("Weight", "எடை") : t("Strength", "வலிமை")}
                  </button>
                ))}
              </div>
              <div className="row">
                <label>
                  {t("Cube", "கியூப்")}
                  <input
                    inputMode="numeric"
                    value={cube}
                    onChange={(e) => {
                      setCube(e.target.value);
                      setPreview("");
                    }}
                  />
                </label>
                <label>
                  {strength ? "MPa" : "kg"}
                  <input
                    inputMode="decimal"
                    value={value}
                    onChange={(e) => setValue(e.target.value)}
                  />
                </label>
              </div>
              {strength && (
                <>
                  <label className="file">
                    {preview
                      ? t("Replace photo", "படத்தை மாற்று")
                      : t(
                          "Attach photo or use camera on save",
                          "படம் இணை அல்லது சேமிக்கும்போது படம் எடு",
                        )}
                    <input
                      type="file"
                      accept="image/*"
                      onChange={async (e) => {
                        const file = e.target.files?.[0];
                        if (file) {
                          setPreview("");
                          try {
                            setPreview(await jpeg(file));
                          } catch {
                            setMessage(failed);
                          }
                        }
                      }}
                    />
                  </label>
                  {preview && (
                    <button onClick={() => setPreview("")}>
                      {t("Remove photo", "படம் நீக்கு")}
                    </button>
                  )}
                </>
              )}
              <button
                className="primary"
                onClick={() => measurement(lot, +cube, kind, value)}
              >
                {t("Review reading", "அளவைச் சரிபார்")}
              </button>
              <h2>{t("Test results", "சோதனை முடிவுகள்")}</h2>
              {readings.map((r) => (
                <button
                  key={r.id}
                  disabled={r.kind !== "strength"}
                  aria-pressed={selected === r.id}
                  onClick={() => setSelected(r.id)}
                >
                  {t("Cube ", "கியூப் ")}
                  {r.cube} · {r.value} {r.kind === "strength" ? "MPa" : "kg"}
                </button>
              ))}
              <div className="row wrap">
                {classes.map((c, i) => (
                  <button
                    key={c}
                    aria-pressed={product === c}
                    onClick={() => setProduct(c)}
                  >
                    {ta ? ["தோட்டம்", "கட்டுமானம்", "தரைக்கல்"][i] : c.split("_")[0]}
                  </button>
                ))}
              </div>
              <p>
                {t(
                  "Release publishes the selected display photo on the QR passport.",
                  "விடுவித்தால் தேர்ந்தெடுத்த கருவிப் படம் QR பதிவில் பொதுவாகத் தெரியும்.",
                )}
              </p>
              <div className="row">
                <button className="hold" onClick={() => decide(lot, false)}>
                  {t("Hold", "நிறுத்து")}
                </button>
                <button
                  className="release"
                  disabled={!selected || !product}
                  onClick={() => decide(lot, true)}
                >
                  {t("Pass & release", "தேர்ச்சி, விடுவி")}
                </button>
              </div>
            </section>
          )}
          {tab === 1 && (
            <>
              {lot && (lot.status === "Pressed" || lot.status === "Curing") && (
                <button
                  className="primary"
                  onClick={() =>
                    ask({
                      label:
                        lot.lot_code +
                        " " +
                        (lot.status === "Pressed"
                          ? t("Start curing", "பதப்படுத்து")
                          : t("Start testing", "சோதனையைத் தொடங்கு")),
                      run: () =>
                        api.advanceBlock(site, lot.id, {
                          target_stage:
                            lot.status === "Pressed" ? "Curing" : "PendingTest",
                        }),
                    })
                  }
                >
                  {lot.lot_code} ·{" "}
                  {lot.status === "Pressed"
                    ? t("Start curing", "பதப்படுத்து")
                    : t("Start testing", "சோதனையைத் தொடங்கு")}
                </button>
              )}
              <section>
                <h2>{t("Press a lot", "புதிய தொகுதி")}</h2>
                <select
                  value={batch}
                  onChange={(e) => batchSet(e.target.value)}
                >
                  <option value="">
                    {t("Choose batch", "தயாரிப்பைத் தேர்வு செய்க")}
                  </option>
                  {batches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.batch_code}
                    </option>
                  ))}
                </select>
                <div className="row">
                  {lines.map((l) => (
                    <button
                      key={l.id}
                      aria-pressed={line === l.id}
                      onClick={() => lineSet(l.id)}
                    >
                      {l.code === "C"
                        ? t("Cement", "சிமெண்ட்")
                        : t("Geopolymer", "ஜியோபாலிமர்")}
                    </button>
                  ))}
                </div>
                <label>
                  {t("Blocks", "கற்கள்")}
                  <input
                    inputMode="numeric"
                    value={qty}
                    onChange={(e) => qtySet(e.target.value)}
                  />
                </label>
                <button
                  disabled={!batch || !line || !/^\d+$/.test(qty) || +qty < 1}
                  className="primary"
                  onClick={() =>
                    ask({
                      label:
                        t("Press ", "அழுத்து ") +
                        qty +
                        " · " +
                        batches.find((b) => b.id === batch)?.batch_code +
                        " · " +
                        lines.find((l) => l.id === line)?.name,
                      run: () =>
                        api.createBlock(site, {
                          batch_id: batch,
                          product_line_id: line,
                          quantity: +qty,
                        }),
                    })
                  }
                >
                  {t("Mark pressed", "அழுத்தியதாகப் பதிவு செய்")}
                </button>
              </section>
            </>
          )}
          {tab === 2 && lot && (
            <section>
              <h2>
                {lot.lot_code} · {lot.quantity}
              </h2>
              <select value={buyer} onChange={(e) => buyerSet(e.target.value)}>
                <option value="">{t("Choose buyer", "வாங்குபவர்")}</option>
                {buyers.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.organization_name}
                  </option>
                ))}
              </select>
              <label>
                {t("Due in minutes", "மீதமுள்ள நிமிடங்கள்")}
                <select
                  value={delay}
                  onChange={(e) => delaySet(+e.target.value)}
                >
                  {[0, 15, 30, 60, 120, 240].map((n) => (
                    <option key={n} value={n}>
                      {n || t("Now", "இப்போது")}
                    </option>
                  ))}
                </select>
              </label>
              <button
                disabled={!buyer}
                className="primary"
                onClick={() =>
                  ask({
                    label:
                      t("Load ", "ஏற்று ") +
                      lot.lot_code +
                      ", " +
                      buyers.find((b) => b.id === buyer)?.organization_name +
                      ", " +
                      delay +
                      t(" minutes", " நிமிடங்கள்"),
                    run: () =>
                      post(path(lot) + "/load", {
                        buyer_id: buyer,
                        due: new Date(Date.now() + 60000 * delay).toISOString(),
                      }),
                  })
                }
              >
                {t("Load", "ஏற்று")}
              </button>
            </section>
          )}
        </>
      )}
    </>
  );
}
