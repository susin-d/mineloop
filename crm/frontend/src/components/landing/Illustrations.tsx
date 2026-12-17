// Original SVG illustrations for the public landing page (no photos, no third-party art).
// They show the MineLoop idea at a glance: a dewatering station beside a settling pond,
// three water outlets, and blocks made from the recovered cake. Swap in real site photos
// later by replacing these components; the layout does not depend on them.

import { useId } from "react";

/* --------------------------------------------------------------- isometric blocks */

type Tone = { top: string; left: string; right: string; line?: string };

export const TONES: Record<string, Tone> = {
  cement: { top: "#e6e4e1", left: "#bdb9b3", right: "#a19c95", line: "#8e8981" },
  geo: { top: "#d9cfc4", left: "#b3a291", right: "#978575", line: "#80705f" },
  paver: { top: "#d98f6a", left: "#b56a48", right: "#9a5638", line: "#7f4429" },
  sand: { top: "#efe2c9", left: "#d4c09c", right: "#bba57f" },
  pallet: { top: "#c9a477", left: "#a67f52", right: "#8c6941" },
};

/** One isometric box. (x, y) is the top corner of the top face. */
function IsoBox({
  x,
  y,
  w,
  d,
  h,
  tone,
  hollow = false,
}: {
  x: number;
  y: number;
  w: number;
  d: number;
  h: number;
  tone: Tone;
  hollow?: boolean;
}) {
  const c = 0.5; // iso slope
  const top = `${x},${y} ${x + w},${y + w * c} ${x + w - d},${y + w * c + d * c} ${x - d},${y + d * c}`;
  const left = `${x - d},${y + d * c} ${x + w - d},${y + w * c + d * c} ${x + w - d},${y + w * c + d * c + h} ${x - d},${y + d * c + h}`;
  const right = `${x + w},${y + w * c} ${x + w - d},${y + w * c + d * c} ${x + w - d},${y + w * c + d * c + h} ${x + w},${y + w * c + h}`;
  return (
    <g>
      <polygon points={left} fill={tone.left} />
      <polygon points={right} fill={tone.right} />
      <polygon points={top} fill={tone.top} />
      {hollow && (
        <>
          <polygon
            points={`${x + w * 0.18 - d * 0.25},${y + w * 0.18 * c + d * 0.25 * c} ${x + w * 0.44 - d * 0.25},${y + w * 0.44 * c + d * 0.25 * c} ${x + w * 0.44 - d * 0.75},${y + w * 0.44 * c + d * 0.75 * c} ${x + w * 0.18 - d * 0.75},${y + w * 0.18 * c + d * 0.75 * c}`}
            fill={tone.right}
            opacity={0.75}
          />
          <polygon
            points={`${x + w * 0.56 - d * 0.25},${y + w * 0.56 * c + d * 0.25 * c} ${x + w * 0.82 - d * 0.25},${y + w * 0.82 * c + d * 0.25 * c} ${x + w * 0.82 - d * 0.75},${y + w * 0.82 * c + d * 0.75 * c} ${x + w * 0.56 - d * 0.75},${y + w * 0.56 * c + d * 0.75 * c}`}
            fill={tone.right}
            opacity={0.75}
          />
        </>
      )}
      {tone.line && (
        <polyline
          points={`${x - d},${y + d * c} ${x + w - d},${y + w * c + d * c} ${x + w},${y + w * c}`}
          fill="none"
          stroke="#ffffff"
          strokeOpacity={0.35}
          strokeWidth={1}
        />
      )}
    </g>
  );
}

/** A pallet stacked with blocks, drawn back-to-front so faces overlap correctly. */
export function BlockStack({
  x,
  y,
  cols = 3,
  rows = 2,
  layers = 4,
  bw = 34,
  bd = 22,
  bh = 16,
  tone = TONES.cement,
  hollow = true,
}: {
  x: number;
  y: number;
  cols?: number;
  rows?: number;
  layers?: number;
  bw?: number;
  bd?: number;
  bh?: number;
  tone?: Tone;
  hollow?: boolean;
}) {
  const gap = 2;
  const c = 0.5;
  const pw = cols * (bw + gap);
  const pd = rows * (bd + gap);
  const items = [];
  // pallet
  items.push(
    <IsoBox key="pallet" x={x} y={y + layers * (bh + 1)} w={pw} d={pd} h={7} tone={TONES.pallet} />
  );
  for (let l = 0; l < layers; l++) {
    for (let r = 0; r < rows; r++) {
      for (let k = 0; k < cols; k++) {
        const bx = x + k * (bw + gap) - r * (bd + gap);
        const by = y + k * (bw + gap) * c + r * (bd + gap) * c + (layers - 1 - l) * (bh + 1);
        items.push(
          <IsoBox
            key={`${l}-${r}-${k}`}
            x={bx}
            y={by}
            w={bw}
            d={bd}
            h={bh}
            tone={tone}
            hollow={hollow && l === layers - 1}
          />
        );
      }
    }
  }
  // pushed pallet first, then bottom layer to top, back to front (painter's order)
  return <g>{items}</g>;
}

/* ------------------------------------------------------------------ hero scene */

export function HeroScene({ className = "" }: { className?: string }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg viewBox="140 190 1320 450" className={className} role="img" aria-label="Illustration: a MineLoop dewatering station beside a settling pond, with three water outlets and pallets of blocks made from the recovered cake">
      <defs>
        <linearGradient id={`${id}hill`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#a9c7c4" />
          <stop offset="1" stopColor="#c9d9d4" />
        </linearGradient>
        <linearGradient id={`${id}ground`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#c9c3b6" />
          <stop offset="1" stopColor="#e9e6e0" />
        </linearGradient>
        <linearGradient id={`${id}wall`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#8a8a8c" />
          <stop offset="0.5" stopColor="#a6a5a3" />
          <stop offset="1" stopColor="#7d7c7d" />
        </linearGradient>
        <linearGradient id={`${id}glass`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#2b3138" />
          <stop offset="1" stopColor="#59636d" />
        </linearGradient>
        <linearGradient id={`${id}bag`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#f4f4f2" />
          <stop offset="0.55" stopColor="#d9d8d3" />
          <stop offset="1" stopColor="#a9a79f" />
        </linearGradient>
        <linearGradient id={`${id}water`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#8ec3ea" />
          <stop offset="1" stopColor="#d7ecf8" />
        </linearGradient>
        <linearGradient id={`${id}wood`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#b8784a" />
          <stop offset="1" stopColor="#8f5734" />
        </linearGradient>
        <radialGradient id={`${id}tree`} cx="0.35" cy="0.3" r="0.8">
          <stop offset="0" stopColor="#3f6b45" />
          <stop offset="1" stopColor="#1d3a26" />
        </radialGradient>
      </defs>

      {/* distant hills */}
      <path d="M0 360 C 200 300, 360 330, 520 310 S 860 290, 1040 318 S 1380 300, 1600 330 L1600 430 L0 430Z" fill={`url(#${id}hill)`} opacity="0.7" />

      {/* trees, left and right edges */}
      {[
        [40, 300, 70], [110, 270, 85], [190, 320, 60], [1440, 280, 80], [1520, 250, 95], [1380, 330, 55],
      ].map(([cx, cy, r], i) => (
        <g key={i}>
          <rect x={cx - 4} y={cy + r * 0.6} width="8" height={r * 0.9} fill="#3b2a1d" />
          <circle cx={cx} cy={cy} r={r} fill={`url(#${id}tree)`} />
          <circle cx={cx - r * 0.5} cy={cy + r * 0.35} r={r * 0.62} fill={`url(#${id}tree)`} />
          <circle cx={cx + r * 0.55} cy={cy + r * 0.3} r={r * 0.6} fill={`url(#${id}tree)`} />
        </g>
      ))}

      {/* ground */}
      <rect x="0" y="420" width="1600" height="220" fill={`url(#${id}ground)`} />

      {/* station building */}
      <g>
        {/* roof slab */}
        <rect x="300" y="250" width="1000" height="22" rx="3" fill="#e9e8e5" />
        <rect x="300" y="268" width="1000" height="8" fill="#b9b8b4" />
        {/* back wall */}
        <rect x="320" y="276" width="960" height="190" fill={`url(#${id}wall)`} />
        {/* panel joints */}
        {Array.from({ length: 12 }).map((_, i) => (
          <line key={i} x1={320 + i * 80} y1="276" x2={320 + i * 80} y2="466" stroke="#6f6e6f" strokeOpacity="0.35" />
        ))}
        {/* glass control room (left) */}
        <rect x="350" y="300" width="250" height="120" fill={`url(#${id}glass)`} />
        {Array.from({ length: 6 }).map((_, i) => (
          <line key={i} x1={350 + i * 42} y1="300" x2={350 + i * 42} y2="420" stroke="#c9d2da" strokeOpacity="0.5" strokeWidth="2" />
        ))}
        <rect x="350" y="300" width="250" height="8" fill="#ffffff" opacity="0.18" />
        {/* geotube bay (centre) */}
        <rect x="640" y="296" width="430" height="170" fill="#5c5f63" />
        <rect x="640" y="296" width="430" height="170" fill="#000" opacity="0.18" />
        {/* the dewatering bag */}
        <path d="M670 440 C 670 372, 720 352, 855 352 C 990 352, 1040 372, 1040 440 Z" fill={`url(#${id}bag)`} />
        {[720, 780, 855, 930, 990].map((x) => (
          <path key={x} d={`M${x} 357 C ${x - 6} 395, ${x - 6} 420, ${x} 440`} stroke="#9b998f" strokeOpacity="0.5" fill="none" />
        ))}
        <rect x="660" y="440" width="390" height="12" rx="3" fill="#8f8e8a" />
        {/* wood fin wall (right) */}
        <rect x="1110" y="296" width="150" height="170" fill={`url(#${id}wood)`} />
        {Array.from({ length: 9 }).map((_, i) => (
          <line key={i} x1={1110 + i * 17} y1="296" x2={1110 + i * 17} y2="466" stroke="#6e3f22" strokeOpacity="0.45" />
        ))}
        {/* three water outlets with coloured caps: A / B / C */}
        {[
          [700, "#257de0"],
          [760, "#00a888"],
          [820, "#f47230"],
        ].map(([x, col]) => (
          <g key={String(x)}>
            <rect x={Number(x)} y="462" width="34" height="46" rx="6" fill="#eef2f6" stroke="#c7cfd8" />
            <rect x={Number(x)} y="458" width="34" height="9" rx="4" fill={String(col)} />
          </g>
        ))}
        {/* columns */}
        {[300, 620, 1090, 1290].map((x) => (
          <rect key={x} x={x} y="272" width="12" height="196" fill="#d7d6d2" />
        ))}
      </g>

      {/* block pallets in the yard */}
      <BlockStack x={440} y={470} cols={3} rows={2} layers={3} tone={TONES.cement} />
      <BlockStack x={1000} y={478} cols={3} rows={2} layers={2} bw={30} bd={20} bh={10} tone={TONES.paver} hollow={false} />
      <BlockStack x={1200} y={470} cols={2} rows={2} layers={3} tone={TONES.geo} />

      {/* settling pond with reflection */}
      <path d="M180 560 C 420 535, 1180 535, 1420 560 L1450 640 L150 640 Z" fill={`url(#${id}water)`} />
      <path d="M180 560 C 420 535, 1180 535, 1420 560" stroke="#ffffff" strokeOpacity="0.8" strokeWidth="3" fill="none" />
      {Array.from({ length: 7 }).map((_, i) => (
        <path key={i} d={`M${300 + i * 150} ${585 + (i % 3) * 14} h ${60 + (i % 2) * 40}`} stroke="#ffffff" strokeOpacity="0.55" strokeWidth="2" strokeLinecap="round" />
      ))}
    </svg>
  );
}

/* ------------------------------------------------------------- product card art */

export function ProductArt({ kind }: { kind: "masonry" | "paver" | "landscape" }) {
  const id = useId().replace(/:/g, "");
  const tone = kind === "paver" ? TONES.paver : kind === "landscape" ? TONES.geo : TONES.cement;
  return (
    <svg viewBox="0 0 440 280" className="h-full w-full" role="img" aria-label={`Illustration of ${kind} blocks on a pallet`}>
      <defs>
        <linearGradient id={`${id}sky`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={kind === "paver" ? "#4f97e6" : kind === "landscape" ? "#86b9e8" : "#a9cdf0"} />
          <stop offset="1" stopColor="#e8f1f9" />
        </linearGradient>
        <linearGradient id={`${id}grass`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#8fb27b" />
          <stop offset="1" stopColor="#5f8a52" />
        </linearGradient>
      </defs>
      <rect width="440" height="280" fill={`url(#${id}sky)`} />
      <path d="M0 175 C 90 150, 180 165, 260 152 S 390 150, 440 160 L440 280 L0 280Z" fill="#b9cfc2" opacity="0.7" />
      <rect x="0" y="196" width="440" height="84" fill={kind === "landscape" ? `url(#${id}grass)` : "#ddd8cf"} />
      {kind === "landscape" &&
        [60, 120, 360, 400].map((x, i) => (
          <circle key={x} cx={x} cy={186 - (i % 2) * 10} r={26 + (i % 2) * 10} fill="#3f6b45" />
        ))}
      <ellipse cx="220" cy="250" rx="150" ry="16" fill="#000" opacity="0.12" />
      <BlockStack
        x={kind === "paver" ? 205 : 210}
        y={kind === "paver" ? 120 : 92}
        cols={3}
        rows={3}
        layers={kind === "paver" ? 4 : 4}
        bw={kind === "paver" ? 40 : 44}
        bd={kind === "paver" ? 26 : 28}
        bh={kind === "paver" ? 12 : 20}
        tone={tone}
        hollow={kind === "masonry"}
      />
    </svg>
  );
}

/* --------------------------------------------------------- big stack (section 5) */

export function BigStack({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 1000 470" className={className} role="img" aria-label="Illustration: a pallet stacked with blocks made from recovered sludge">
      <ellipse cx="500" cy="440" rx="400" ry="26" fill="#000" opacity="0.1" />
      <BlockStack x={430} y={40} cols={5} rows={3} layers={5} bw={78} bd={50} bh={34} tone={TONES.cement} />
    </svg>
  );
}

/* ---------------------------------------------------------- aerial site (bento) */

export function AerialSite({ className = "" }: { className?: string }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg viewBox="0 0 400 420" className={className} role="img" aria-label="Illustration: an aerial view of a site with settling pits and block yards" preserveAspectRatio="xMidYMid slice">
      <defs>
        <linearGradient id={`${id}land`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#c9d8c0" />
          <stop offset="1" stopColor="#6f9563" />
        </linearGradient>
      </defs>
      <rect width="400" height="420" fill={`url(#${id}land)`} />
      {Array.from({ length: 40 }).map((_, i) => (
        <circle key={i} cx={(i * 97) % 400} cy={120 + ((i * 53) % 300)} r={10 + (i % 4) * 4} fill="#3f6b45" opacity={0.75} />
      ))}
      <path d="M-10 260 C 80 220, 160 300, 240 250 S 380 230, 420 260" stroke="#e8e1d2" strokeWidth="16" fill="none" opacity="0.9" />
      {[
        [80, 200],
        [250, 300],
      ].map(([x, y]) => (
        <ellipse key={x} cx={x} cy={y} rx="46" ry="22" fill="#8ec3ea" stroke="#ffffff" strokeWidth="3" />
      ))}
      <BlockStack x={190} y={150} cols={2} rows={2} layers={2} bw={22} bd={14} bh={10} tone={TONES.cement} />
      <BlockStack x={320} y={210} cols={2} rows={2} layers={3} bw={20} bd={13} bh={9} tone={TONES.geo} />
      <BlockStack x={120} y={300} cols={3} rows={2} layers={2} bw={20} bd={13} bh={8} tone={TONES.paver} hollow={false} />
    </svg>
  );
}

/* ------------------------------------------------------------ wireframe globe */

export function Globe({ className = "" }: { className?: string }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg viewBox="0 0 300 300" className={className} aria-hidden="true">
      <defs>
        <radialGradient id={`${id}g`} cx="0.6" cy="0.7" r="0.7">
          <stop offset="0" stopColor="#7b55d9" stopOpacity="0.9" />
          <stop offset="1" stopColor="#1b1b22" stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle cx="150" cy="150" r="130" fill={`url(#${id}g)`} />
      <g fill="none" stroke="#8f84b8" strokeOpacity="0.55" strokeWidth="1">
        <circle cx="150" cy="150" r="130" />
        {[30, 60, 90, 115].map((rx) => (
          <ellipse key={rx} cx="150" cy="150" rx={rx} ry="130" transform="rotate(-25 150 150)" />
        ))}
        {[-90, -50, -10, 30, 70, 105].map((dy) => (
          <ellipse key={dy} cx="150" cy={150 + dy} rx={Math.sqrt(Math.max(130 * 130 - dy * dy, 0))} ry="14" transform="rotate(-25 150 150)" />
        ))}
      </g>
    </svg>
  );
}
