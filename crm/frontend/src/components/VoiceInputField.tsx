"use client";

import { Mic, MicOff } from "lucide-react";
import { useEffect, useRef, useState } from "react";

interface VoiceInputFieldProps {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function VoiceInputField({
  id,
  label,
  value,
  onChange,
  placeholder,
}: VoiceInputFieldProps) {
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const recRef = useRef<SpeechRecognitionLike | null>(null);

  useEffect(() => {
    const win = window as unknown as Record<string, unknown>;
    const SpeechRec = (win.SpeechRecognition || win.webkitSpeechRecognition) as
      | (new () => SpeechRecognitionLike)
      | undefined;
    if (SpeechRec) {
      setSupported(true);
      const rec = new SpeechRec();
      rec.lang = "en-IN";
      rec.interimResults = false;
      rec.continuous = false;
      rec.onresult = (ev) => {
        const transcript = ev.results[0]?.[0]?.transcript?.trim();
        if (transcript) {
          onChange(value ? `${value} ${transcript}` : transcript);
        }
      };
      rec.onerror = () => setListening(false);
      rec.onend = () => setListening(false);
      recRef.current = rec;
    }
  }, [onChange, value]);

  const toggleListening = () => {
    const rec = recRef.current;
    if (!rec) return;
    if (listening) {
      rec.stop();
      setListening(false);
    } else {
      setListening(true);
      rec.start();
    }
  };

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2">
        <label htmlFor={id} className="text-sm font-semibold text-[#181a18]">
          {label}
        </label>
        {supported ? (
          <button
            type="button"
            onClick={toggleListening}
            aria-pressed={listening}
            className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg border px-3 text-sm font-semibold transition-colors ${
              listening
                ? "border-[#b43b2b] bg-[#fbeae7] text-[#962f21]"
                : "border-[#dad6cc] bg-white text-[#181a18] hover:bg-[#eeece5]"
            }`}
          >
            {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            {listening ? "Stop voice" : "Speak note"}
          </button>
        ) : (
          <span className="text-xs text-[#5a5f59]">Typed entry active (offline-safe)</span>
        )}
      </div>
      <textarea
        id={id}
        rows={3}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder || "Speak or type operator observation..."}
        className="w-full rounded-lg border border-[#dad6cc] bg-white px-3.5 py-2.5 text-sm text-[#181a18] placeholder:text-[#7c8079]"
      />
    </div>
  );
}
