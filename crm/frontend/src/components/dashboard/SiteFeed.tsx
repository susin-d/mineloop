"use client";

// Demo AI chat panel replacing the Site feed on the dashboard.
// Preserves the SiteFeed prop signature so callers remain unchanged.

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ArrowUp, Radio, Sparkles } from "lucide-react";
import type { DashboardSummary } from "@/lib/types";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  time: string;
}

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    id: "m1",
    role: "user",
    text: "How is ML-01 doing this week?",
    time: "11:46 AM",
  },
  {
    id: "m2",
    role: "assistant",
    text: "This week ML-01 graded 6.5k L of water — 6.1k L reusable (94% Grade A + B). Strength tests are 11 / 12 passed (93.9%), with 8 lots Released.",
    time: "11:46 AM",
  },
  {
    id: "m3",
    role: "user",
    text: "Any lots waiting on QA right now?",
    time: "11:48 AM",
  },
  {
    id: "m4",
    role: "assistant",
    text: "Yes — 2 lots are awaiting test: ML-01-L101 (120 blocks) and ML-01-L102 (140 blocks). 1 failed lot is Held and blocked from dispatch.",
    time: "11:48 AM",
  },
  {
    id: "m5",
    role: "user",
    text: "Check Station 1–3 status",
    time: "11:50 AM",
  },
  {
    id: "m6",
    role: "assistant",
    text: "All 24 checks passed on laptop-hub-01. Station 1 reads 1249 g (stop clear), Station 2 is on Grade A, and Station 3 pit relay is ON.",
    time: "11:50 AM",
  },
];

function demoReply(prompt: string): string {
  const q = prompt.toLowerCase();
  if (q.includes("water") || q.includes("grade")) {
    return "Weekly water recovery is 6.5k L total: 6.1k L reusable (Grade A + B) and the rest recirculated to Grade C.";
  }
  if (q.includes("lot") || q.includes("test") || q.includes("qa")) {
    return "There are 24 lots in the pipeline: 3 Pressed, 5 Curing, 2 awaiting test (ML-01-L101 & ML-01-L102), 8 Released, 1 Held, and 6 Dispatched.";
  }
  if (q.includes("hub") || q.includes("station") || q.includes("fault")) {
    return "laptop-hub-01 is online with 24 Healthy checks, 0 Warnings, and 0 Faults across Stations 1–3.";
  }
  return "In demo mode, ML-01 is running normally with 6.1k L reusable water, 93.9% strength pass rate, and all 3 stations healthy.";
}

export function SiteFeed({
  hubsOnline,
  hubsTotal,
}: {
  feed: DashboardSummary["feed"];
  hubsOnline: number;
  hubsTotal: number;
  faultsOnly: boolean;
  onToggleFaults: () => void;
}) {
  const [messages, setMessages] = useState<ChatMessage[]>(INITIAL_MESSAGES);
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages.length]);

  const handleSend = (e: React.FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text) return;
    const now = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    setMessages((prev) => [
      ...prev,
      { id: `u-${Date.now()}`, role: "user", text, time: now },
      { id: `a-${Date.now() + 1}`, role: "assistant", text: demoReply(text), time: now },
    ]);
    setInput("");
  };

  return (
    <section
      className="ml-card-soft relative flex h-full min-h-[420px] flex-col overflow-hidden"
      aria-label="MineLoop AI chat"
    >
      <div className="flex items-center gap-3 px-5 pt-5">
        <span
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#1b1b22] text-white"
          aria-hidden="true"
        >
          <Sparkles className="h-4 w-4" strokeWidth={1.75} />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="text-[1.05rem] font-medium">MineLoop AI</h2>
          <p className="text-xs text-[#6b6b78]">
            Demo assistant · {hubsTotal === 0 ? "offline" : `${hubsOnline}/${hubsTotal} hub online`}
          </p>
        </div>
        <Link
          href="/hubs"
          className="ml-icon-btn h-10 w-10"
          title="Open Site hubs"
          aria-label="Open Site hubs"
        >
          <Radio className="h-4 w-4" strokeWidth={1.75} />
        </Link>
      </div>

      <div
        className="ml-scroll-thin relative flex-1 overflow-y-auto px-5 pb-24 pt-5"
        role="log"
        aria-live="polite"
      >
        <ol className="space-y-4">
          {messages.map((m) => {
            if (m.role === "user") {
              return (
                <li key={m.id} className="flex justify-end gap-2.5">
                  <div className="flex max-w-[85%] flex-col items-end gap-1">
                    <p className="ml-bubble-me rounded-[18px] rounded-tr-md px-3.5 py-2 text-[13px] leading-snug text-[#1b1b22]">
                      {m.text}
                    </p>
                    <span className="text-[10px] text-[#9a99a6]">{m.time}</span>
                  </div>
                  <span
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#f3e3c9] to-[#e8d2f3] text-[10px] font-semibold ring-2 ring-white"
                    title="Demo Operator"
                  >
                    DO
                  </span>
                </li>
              );
            }
            return (
              <li key={m.id} className="flex gap-2.5">
                <span className="ml-orb mt-0.5 h-8 w-8 shrink-0 rounded-full" aria-hidden="true" />
                <div className="max-w-[86%]">
                  <p className="mb-0.5 flex items-center gap-2 text-[10px] font-medium text-[#3b3b46]">
                    MineLoop AI <span className="font-normal text-[#9a99a6]">{m.time}</span>
                  </p>
                  <p className="rounded-[18px] rounded-tl-md bg-white/85 px-3.5 py-2 text-[13px] leading-snug text-[#1b1b22] ring-1 ring-[#ebe8f0]">
                    {m.text}
                  </p>
                </div>
              </li>
            );
          })}
        </ol>
        <div ref={endRef} />
      </div>

      <div className="ml-glow-bottom pointer-events-none absolute inset-x-0 bottom-0 h-32" />
      <form onSubmit={handleSend} className="absolute inset-x-4 bottom-4">
        <label className="flex h-12 items-center gap-2 rounded-full border border-white bg-white/95 pl-4 pr-1.5 shadow-sm backdrop-blur">
          <span className="sr-only">Ask MineLoop AI</span>
          <input
            value={input}
            onChange={(ev) => setInput(ev.target.value)}
            placeholder="Ask MineLoop AI…"
            className="h-full min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-[#9a99a6]"
          />
          <button
            type="submit"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#1b1b22] text-white transition-opacity hover:opacity-90"
            aria-label="Send message"
          >
            <ArrowUp className="h-4 w-4" />
          </button>
        </label>
      </form>
    </section>
  );
}
