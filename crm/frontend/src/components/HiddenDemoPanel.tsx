"use client";

// Hidden right-side demo control drawer for the CRM workspace.
// Trigger: Alt+Shift+D or 5 rapid clicks on the MineLoop brand mark.

import { useEffect, useState } from "react";
import { X } from "lucide-react";
import {
  applyDemoPreset,
  defaultDemoState,
  getDemoState,
  saveDemoState,
  subscribeDemo,
  tickDemoDrift,
  updateDemoState,
  type CrmDemoState,
  type DemoPreset,
} from "@/lib/demoStore";
import type { BlockStatus } from "@/lib/types";

type TabId = "mode" | "crm" | "hub" | "health";

const LOT_STAGES: BlockStatus[] = [
  "Pressed",
  "Curing",
  "PendingTest",
  "Released",
  "Held",
  "Dispatched",
];

function SliderField({
  label,
  value,
  min,
  max,
  step = 1,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  onChange: (val: number) => void;
}) {
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs text-[#dddbe8]">
        <span>{label}</span>
        <span className="font-mono-code text-[#c8bcff]">{value}</span>
      </div>
      <div className="flex items-center gap-2">
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(e) => onChange(Number(e.target.value))}
          className="flex-1 accent-[#b48ae8]"
        />
        <input
          type="number"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(e) => onChange(Number(e.target.value) || 0)}
          className="w-20 rounded-lg border border-white/15 bg-[#12121a] px-2 py-1 text-xs text-white"
        />
      </div>
    </div>
  );
}

function ToggleRow({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (next: boolean) => void;
}) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-2 text-xs text-[#dddbe8]">
      <span>{label}</span>
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="h-4 w-4 accent-[#b48ae8]"
      />
    </label>
  );
}

export function HiddenDemoPanel({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const [tab, setTab] = useState<TabId>(() => {
    if (typeof window === "undefined") return "mode";
    const saved = window.sessionStorage.getItem("mineloop_crm_demo_panel_tab");
    return saved === "crm" || saved === "hub" || saved === "health" ? saved : "mode";
  });
  const selectTab = (next: TabId) => {
    setTab(next);
    try {
      window.sessionStorage.setItem("mineloop_crm_demo_panel_tab", next);
    } catch {
      // ignore storage errors
    }
  };
  const [state, setState] = useState<CrmDemoState>(() => getDemoState());
  const [ntuInput, setNtuInput] = useState("15.2");
  const [batchInput, setBatchInput] = useState("B-105");
  const [faultInput, setFaultInput] = useState(state.hub.fault);
  const [statusNote, setStatusNote] = useState("Alt+Shift+D to toggle");

  useEffect(() => {
    const sync = () => {
      const s = getDemoState();
      setState(s);
      setFaultInput(s.hub.fault);
    };
    sync();
    return subscribeDemo(sync);
  }, []);

  // Gentle live drift for Site Hubs demo values when enabled
  useEffect(() => {
    if (!state.enabled || !state.autoDrift) return;
    const id = setInterval(() => {
      tickDemoDrift();
      window.dispatchEvent(new CustomEvent("mineloop-demo-change"));
    }, 3000);
    return () => clearInterval(id);
  }, [state.enabled, state.autoDrift]);

  const note = (msg: string) => setStatusNote(`${msg} · ${new Date().toLocaleTimeString()}`);

  const runPreset = (preset: DemoPreset, label: string) => {
    applyDemoPreset(preset);
    note(`Preset: ${label}`);
  };

  if (!open) return null;

  return (
    <aside
      aria-label="CRM demo control panel"
      className="no-print fixed inset-y-0 right-0 z-[9999] flex w-[390px] max-w-[94vw] flex-col border-l border-white/10 bg-[#1b1b24] text-[#f4f2f7] shadow-[-8px_0_36px_rgba(15,14,24,0.45)]"
    >
      <div className="flex items-center justify-between border-b border-white/10 bg-[#252337] px-4 py-3.5">
        <div className="flex items-center gap-2">
          <strong className="text-sm font-semibold tracking-tight">CRM Demo Control</strong>
          <span
            className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${
              state.enabled ? "bg-[#1c7c54] text-[#dbf5e3]" : "bg-[#3a3754] text-[#e9ddfb]"
            }`}
          >
            {state.enabled ? "DEMO ON" : "LIVE"}
          </span>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close demo panel"
          className="inline-flex items-center gap-1 rounded-lg border border-white/20 px-2.5 py-1 text-xs font-medium text-white hover:bg-white/10"
        >
          <X className="h-3.5 w-3.5" /> Close
        </button>
      </div>

      <div className="grid grid-cols-4 gap-1.5 border-b border-white/10 px-3 py-2.5">
        {(
          [
            ["mode", "Presets"],
            ["crm", "CRM KPIs"],
            ["hub", "Stations"],
            ["health", "Health"],
          ] as [TabId, string][]
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => selectTab(id)}
            className={`rounded-lg py-1.5 text-xs font-semibold transition-colors ${
              tab === id ? "bg-[#e9ddfb] text-[#1b1b24]" : "bg-white/5 text-[#c8c6d8] hover:bg-white/10"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="flex-1 space-y-3.5 overflow-y-auto px-4 py-3.5 text-xs">
        {tab === "mode" && (
          <>
            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Demo Mode
              </h4>
              <ToggleRow
                label="Enable CRM Demo Mode (overrides all pages)"
                checked={state.enabled}
                onChange={(v) => {
                  updateDemoState((d) => {
                    d.enabled = v;
                  });
                  note(v ? "CRM Demo Mode ON" : "Returned to Live CRM API");
                }}
              />
              <ToggleRow
                label="Auto-drift live station readings"
                checked={state.autoDrift}
                onChange={(v) => {
                  updateDemoState((d) => {
                    d.autoDrift = v;
                  });
                  note(v ? "Auto-drift ON" : "Values pinned");
                }}
              />
              <p className="text-[11px] text-[#9c9ab0]">
                Client-side only — never writes fake rows to the production database or commands hardware.
              </p>
            </section>

            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                One-Click Scenarios
              </h4>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => runPreset("healthy", "Healthy Production")}
                  className="rounded-xl bg-[#6f9fe6] px-2.5 py-2 font-semibold text-[#11131d] hover:opacity-90"
                >
                  Healthy Run
                </button>
                <button
                  type="button"
                  onClick={() => runPreset("high_output", "High Output Week")}
                  className="rounded-xl border border-white/15 bg-[#312f48] px-2.5 py-2 font-semibold hover:bg-[#434062]"
                >
                  High Output
                </button>
                <button
                  type="button"
                  onClick={() => runPreset("high_turbidity", "High Turbidity")}
                  className="rounded-xl border border-white/15 bg-[#312f48] px-2.5 py-2 font-semibold hover:bg-[#434062]"
                >
                  High Turbidity → C
                </button>
                <button
                  type="button"
                  onClick={() => runPreset("fault_estop", "E-Stop Lock")}
                  className="rounded-xl bg-[#92241f] px-2.5 py-2 font-semibold text-white hover:opacity-90"
                >
                  E-Stop Fault
                </button>
                <button
                  type="button"
                  onClick={() => runPreset("empty", "Empty Site")}
                  className="rounded-xl border border-white/15 bg-[#312f48] px-2.5 py-2 font-semibold hover:bg-[#434062]"
                >
                  Empty / Zeros
                </button>
                <button
                  type="button"
                  onClick={() => {
                    const fresh = defaultDemoState();
                    fresh.enabled = state.enabled;
                    saveDemoState(fresh);
                    note("Reset to defaults");
                  }}
                  className="rounded-xl border border-white/15 bg-[#312f48] px-2.5 py-2 font-semibold hover:bg-[#434062]"
                >
                  Reset Defaults
                </button>
              </div>
            </section>

            <section className="space-y-2 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Demo Site Identity
              </h4>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  value={state.site.code}
                  placeholder="Site code"
                  onChange={(e) =>
                    updateDemoState((d) => {
                      d.site.code = e.target.value;
                    })
                  }
                  className="rounded-lg border border-white/15 bg-[#12121a] px-2.5 py-1.5 text-xs text-white"
                />
                <input
                  type="text"
                  value={state.site.name}
                  placeholder="Site name"
                  onChange={(e) =>
                    updateDemoState((d) => {
                      d.site.name = e.target.value;
                    })
                  }
                  className="rounded-lg border border-white/15 bg-[#12121a] px-2.5 py-1.5 text-xs text-white"
                />
              </div>
            </section>
          </>
        )}

        {tab === "crm" && (
          <>
            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Water Graded (Litres)
              </h4>
              <SliderField
                label="Grade A (Plant Wash)"
                value={state.water.gradeA}
                min={0}
                max={25000}
                step={100}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.water.gradeA = v;
                  })
                }
              />
              <SliderField
                label="Grade B (Curing / Dust)"
                value={state.water.gradeB}
                min={0}
                max={15000}
                step={100}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.water.gradeB = v;
                  })
                }
              />
              <SliderField
                label="Grade C (Recirculated)"
                value={state.water.gradeC}
                min={0}
                max={10000}
                step={50}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.water.gradeC = v;
                  })
                }
              />
            </section>

            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Strength Tests &amp; Orders
              </h4>
              <div className="grid grid-cols-2 gap-2">
                <label className="space-y-1">
                  <span className="text-[#c8c6d8]">Pass (Period)</span>
                  <input
                    type="number"
                    min={0}
                    value={state.tests.passPeriod}
                    onChange={(e) =>
                      updateDemoState((d) => {
                        d.tests.passPeriod = Math.max(0, Number(e.target.value) || 0);
                      })
                    }
                    className="w-full rounded-lg border border-white/15 bg-[#12121a] px-2 py-1 text-white"
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-[#c8c6d8]">Fail (Period)</span>
                  <input
                    type="number"
                    min={0}
                    value={state.tests.failPeriod}
                    onChange={(e) =>
                      updateDemoState((d) => {
                        d.tests.failPeriod = Math.max(0, Number(e.target.value) || 0);
                      })
                    }
                    className="w-full rounded-lg border border-white/15 bg-[#12121a] px-2 py-1 text-white"
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-[#c8c6d8]">Orders</span>
                  <input
                    type="number"
                    min={0}
                    value={state.ordersInPeriod}
                    onChange={(e) =>
                      updateDemoState((d) => {
                        d.ordersInPeriod = Math.max(0, Number(e.target.value) || 0);
                      })
                    }
                    className="w-full rounded-lg border border-white/15 bg-[#12121a] px-2 py-1 text-white"
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-[#c8c6d8]">Batches</span>
                  <input
                    type="number"
                    min={0}
                    value={state.batchesInPeriod}
                    onChange={(e) =>
                      updateDemoState((d) => {
                        d.batchesInPeriod = Math.max(0, Number(e.target.value) || 0);
                      })
                    }
                    className="w-full rounded-lg border border-white/15 bg-[#12121a] px-2 py-1 text-white"
                  />
                </label>
              </div>
            </section>

            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Block Lots Pipeline
              </h4>
              <div className="grid grid-cols-3 gap-2">
                {LOT_STAGES.map((stage) => (
                  <label key={stage} className="space-y-1">
                    <span className="block truncate text-[11px] text-[#c8c6d8]">{stage}</span>
                    <input
                      type="number"
                      min={0}
                      max={99}
                      value={state.lots[stage]}
                      onChange={(e) =>
                        updateDemoState((d) => {
                          d.lots[stage] = Math.max(0, Number(e.target.value) || 0);
                        })
                      }
                      className="w-full rounded-lg border border-white/15 bg-[#12121a] px-2 py-1 text-white"
                    />
                  </label>
                ))}
              </div>
            </section>

            <section className="space-y-2 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Inject Site Feed Event
              </h4>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => {
                    updateDemoState((d) => {
                      const nextSeq = (d.feed[0]?.seq ?? 100) + 1;
                      d.feed.unshift({
                        seq: nextSeq,
                        event_type: "water.graded",
                        event_time: new Date().toISOString(),
                        batch_code: batchInput || "B-DEMO",
                        data: { grade: d.hub.uno.target, litres: 280, ntu: Number(ntuInput) || 15 },
                        projection: "applied",
                      });
                    });
                    note("Added water.graded event");
                  }}
                  className="rounded-xl border border-white/15 bg-[#312f48] px-2.5 py-1.5 font-semibold hover:bg-[#434062]"
                >
                  + Water Graded
                </button>
                <button
                  type="button"
                  onClick={() => {
                    updateDemoState((d) => {
                      const nextSeq = (d.feed[0]?.seq ?? 100) + 1;
                      d.feed.unshift({
                        seq: nextSeq,
                        event_type: "fault.raised",
                        event_time: new Date().toISOString(),
                        batch_code: batchInput || "B-DEMO",
                        data: { reason: "Turbidity spike -> Grade C" },
                        projection: "applied",
                      });
                    });
                    note("Added fault event");
                  }}
                  className="rounded-xl bg-[#92241f] px-2.5 py-1.5 font-semibold hover:opacity-90"
                >
                  + Fault Event
                </button>
              </div>
            </section>
          </>
        )}

        {tab === "hub" && (
          <>
            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Station 1 · Mega (Dewatering)
              </h4>
              <ToggleRow
                label="Station 1 Online"
                checked={state.hub.mega.online}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.mega.online = v;
                  })
                }
              />
              <SliderField
                label="Weight (grams)"
                value={state.hub.mega.grams}
                min={0}
                max={5000}
                step={10}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.mega.grams = v;
                    d.hub.mega.raw = 2000 + v * 2;
                  })
                }
              />
              <ToggleRow
                label="E-Stop Open (Fault)"
                checked={state.hub.mega.estop}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.mega.estop = v;
                    if (v) {
                      d.hub.fault = "Stop input active";
                      d.hub.openFaults = ["Stop input active"];
                      d.hub.pit.pump = "off";
                    } else if (d.hub.fault === "Stop input active") {
                      d.hub.fault = "";
                      d.hub.openFaults = [];
                    }
                  })
                }
              />
            </section>

            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Station 2 · Uno (Grading)
              </h4>
              <ToggleRow
                label="Station 2 Online"
                checked={state.hub.uno.online}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.uno.online = v;
                  })
                }
              />
              <div className="flex items-center justify-between gap-2">
                <span>Outlet Grade</span>
                <select
                  value={state.hub.uno.target}
                  onChange={(e) => {
                    const g = e.target.value as "A" | "B" | "C";
                    updateDemoState((d) => {
                      d.hub.uno.target = g;
                      d.hub.uno.outlet = g;
                      d.hub.uno.grade = g;
                    });
                  }}
                  className="rounded-lg border border-white/15 bg-[#12121a] px-2.5 py-1 text-white"
                >
                  <option value="A">Grade A</option>
                  <option value="B">Grade B</option>
                  <option value="C">Grade C</option>
                </select>
              </div>
              <SliderField
                label="Turbidity ADC (0–1023)"
                value={state.hub.uno.adc}
                min={0}
                max={1023}
                step={5}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.uno.adc = v;
                  })
                }
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  step="0.1"
                  value={ntuInput}
                  onChange={(e) => setNtuInput(e.target.value)}
                  placeholder="NTU"
                  className="rounded-lg border border-white/15 bg-[#12121a] px-2 py-1 text-white"
                />
                <input
                  type="text"
                  value={batchInput}
                  onChange={(e) => setBatchInput(e.target.value)}
                  placeholder="Batch"
                  className="rounded-lg border border-white/15 bg-[#12121a] px-2 py-1 text-white"
                />
              </div>
              <button
                type="button"
                onClick={() => {
                  const ntu = Number(ntuInput) || 0;
                  updateDemoState((d) => {
                    d.hub.uno.manualNtu.push({
                      at: Math.floor(Date.now() / 1000),
                      ntu,
                      batch: batchInput || "B-DEMO",
                    });
                  });
                  note(`Added ${ntu} NTU sample`);
                }}
                className="w-full rounded-xl bg-[#6f9fe6] py-1.5 font-semibold text-[#11131d]"
              >
                + Add Lab NTU Sample
              </button>
            </section>

            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Station 3 · Pit Node
              </h4>
              <ToggleRow
                label="Station 3 Online"
                checked={state.hub.pit.online}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.pit.online = v;
                  })
                }
              />
              <ToggleRow
                label="Level Probe Full"
                checked={state.hub.pit.level === "full"}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.pit.level = v ? "full" : "ok";
                    if (v) d.hub.pit.pump = "off";
                  })
                }
              />
              <ToggleRow
                label="Pump Relay Running"
                checked={state.hub.pit.pump === "on"}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.pit.pump = v ? "on" : "off";
                  })
                }
              />
              <ToggleRow
                label="Tactile STOP Pressed"
                checked={state.hub.pit.stop}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.pit.stop = v;
                    if (v) {
                      d.hub.pit.pump = "off";
                      d.hub.fault = "Pit STOP or timeout";
                      d.hub.openFaults = ["Pit STOP or timeout"];
                    }
                  })
                }
              />
            </section>
          </>
        )}

        {tab === "health" && (
          <>
            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Hub Fault &amp; Status
              </h4>
              <ToggleRow
                label="Hub Online"
                checked={state.hub.online}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.online = v;
                    d.hubsOnline = v ? Math.max(1, d.hubsTotal) : 0;
                  })
                }
              />
              <input
                type="text"
                value={faultInput}
                onChange={(e) => setFaultInput(e.target.value)}
                placeholder="Fault message (empty = healthy)"
                className="w-full rounded-lg border border-white/15 bg-[#12121a] px-2.5 py-1.5 text-white"
              />
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => {
                    const msg = faultInput.trim() || "Manual demo fault";
                    updateDemoState((d) => {
                      d.hub.fault = msg;
                      d.hub.openFaults = [msg];
                    });
                    note("Fault set");
                  }}
                  className="rounded-xl bg-[#92241f] py-1.5 font-semibold"
                >
                  Set Fault
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setFaultInput("");
                    updateDemoState((d) => {
                      d.hub.fault = "";
                      d.hub.openFaults = [];
                      d.hub.mega.estop = false;
                      d.hub.pit.stop = false;
                    });
                    note("Faults cleared");
                  }}
                  className="rounded-xl bg-[#6f9fe6] py-1.5 font-semibold text-[#11131d]"
                >
                  Clear Faults
                </button>
              </div>
            </section>

            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                Hub Host Metrics
              </h4>
              <SliderField
                label="CPU (%)"
                value={state.hub.host.cpu}
                min={0}
                max={100}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.host.cpu = v;
                  })
                }
              />
              <SliderField
                label="RAM (%)"
                value={state.hub.host.ram}
                min={0}
                max={100}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.host.ram = v;
                  })
                }
              />
              <SliderField
                label="Storage (%)"
                value={state.hub.host.storage}
                min={0}
                max={100}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.host.storage = v;
                  })
                }
              />
              <SliderField
                label="Temperature (°C)"
                value={state.hub.host.temperature}
                min={20}
                max={100}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.host.temperature = v;
                  })
                }
              />
            </section>

            <section className="space-y-2.5 rounded-2xl border border-white/10 bg-white/5 p-3">
              <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[#c8bcff]">
                GSM Modem
              </h4>
              <ToggleRow
                label="Modem Connected"
                checked={state.hub.gsm.connected}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.gsm.connected = v;
                  })
                }
              />
              <ToggleRow
                label="SIM Ready"
                checked={state.hub.gsm.simReady}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.gsm.simReady = v;
                  })
                }
              />
              <ToggleRow
                label="Network Registered"
                checked={state.hub.gsm.registered}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.gsm.registered = v;
                  })
                }
              />
              <SliderField
                label="Signal CSQ (0–31)"
                value={state.hub.gsm.signal}
                min={0}
                max={31}
                onChange={(v) =>
                  updateDemoState((d) => {
                    d.hub.gsm.signal = v;
                  })
                }
              />
            </section>
          </>
        )}
      </div>

      <div className="border-t border-white/10 bg-[#16161f] px-4 py-2 text-[11px] text-[#bfeee3]">
        {statusNote}
      </div>
    </aside>
  );
}
