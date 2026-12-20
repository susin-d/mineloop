import React from "react";
import {
  AbsoluteFill,
  Easing,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

const FONT = "'Poppins', 'Segoe UI', system-ui, -apple-system, sans-serif";
const MONO = "'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace";

/* ----------------------------------------------------------- Brand Mark SVG */
const AnimatedLogoMark: React.FC<{ size?: number; delay?: number }> = ({
  size = 120,
  delay = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const f = Math.max(0, frame - delay);

  const dropSpring = spring({
    frame: f,
    fps,
    config: { damping: 12, stiffness: 120, mass: 0.8 },
  });
  const blockSpring = spring({
    frame: Math.max(0, f - 6),
    fps,
    config: { damping: 15, stiffness: 130 },
  });
  const lineSpring = spring({
    frame: Math.max(0, f - 14),
    fps,
    config: { damping: 18, stiffness: 140 },
  });

  const dropY = interpolate(dropSpring, [0, 1], [-22, 0]);
  const dropScale = interpolate(dropSpring, [0, 1], [0.4, 1]);
  const blockScaleX = interpolate(blockSpring, [0, 1], [0.2, 1]);

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      style={{ overflow: "visible" }}
    >
      <defs>
        <linearGradient id="ml-promo-grad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#b48ae8" />
          <stop offset="52%" stopColor="#6f9fe6" />
          <stop offset="100%" stopColor="#4fc3b0" />
        </linearGradient>
        <filter id="ml-glow" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="2.4" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>
      <g filter="url(#ml-glow)">
        <rect
          x="5"
          y="22"
          width="30"
          height="13"
          rx="4"
          fill="none"
          stroke="url(#ml-promo-grad)"
          strokeWidth="3"
          opacity={blockSpring}
          style={{
            transformOrigin: "20px 28.5px",
            transform: `scaleX(${blockScaleX})`,
          }}
        />
        <path
          d="M20 4c4.8 5.6 7.2 9.4 7.2 12.3A7.2 7.2 0 0 1 12.8 16.3C12.8 13.4 15.2 9.6 20 4Z"
          fill="url(#ml-promo-grad)"
          opacity={dropSpring}
          style={{
            transformOrigin: "20px 14px",
            transform: `translateY(${dropY}px) scale(${dropScale})`,
          }}
        />
        <path
          d="M12 28.5h16"
          stroke="url(#ml-promo-grad)"
          strokeWidth="3"
          strokeLinecap="round"
          strokeDasharray="16"
          strokeDashoffset={interpolate(lineSpring, [0, 1], [16, 0])}
        />
      </g>
    </svg>
  );
};

/* ----------------------------------------------------- Ambient Studio Canvas */
const AmbientBackdrop: React.FC = () => {
  const frame = useCurrentFrame();
  const drift1X = Math.sin(frame / 55) * 80;
  const drift1Y = Math.cos(frame / 70) * 50;
  const drift2X = Math.cos(frame / 60) * 90;
  const drift2Y = Math.sin(frame / 50) * 60;
  const drift3 = Math.sin(frame / 80) * 70;

  return (
    <AbsoluteFill
      style={{
        background: "#090c16",
        overflow: "hidden",
      }}
    >
      {/* Subtle animated perspective grid */}
      <div
        style={{
          position: "absolute",
          inset: -60,
          backgroundImage:
            "linear-gradient(rgba(140,160,220,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(140,160,220,0.06) 1px, transparent 1px)",
          backgroundSize: "72px 72px",
          transform: `translateY(${(frame * 0.45) % 72}px)`,
          maskImage:
            "radial-gradient(ellipse 75% 70% at 50% 50%, black 30%, transparent 100%)",
          WebkitMaskImage:
            "radial-gradient(ellipse 75% 70% at 50% 50%, black 30%, transparent 100%)",
        }}
      />

      {/* Glowing ambient orbs */}
      <div
        style={{
          position: "absolute",
          left: -180 + drift1X,
          top: -160 + drift1Y,
          width: 820,
          height: 820,
          borderRadius: "50%",
          background:
            "radial-gradient(circle, rgba(42,111,211,0.34) 0%, transparent 68%)",
          filter: "blur(30px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          right: -180 + drift2X,
          bottom: -200 + drift2Y,
          width: 860,
          height: 860,
          borderRadius: "50%",
          background:
            "radial-gradient(circle, rgba(79,195,176,0.28) 0%, transparent 68%)",
          filter: "blur(32px)",
        }}
      />
      <div
        style={{
          position: "absolute",
          left: "45%",
          top: "12%",
          transform: `translateX(${drift3}px)`,
          width: 640,
          height: 640,
          borderRadius: "50%",
          background:
            "radial-gradient(circle, rgba(180,138,232,0.24) 0%, transparent 68%)",
          filter: "blur(36px)",
        }}
      />
    </AbsoluteFill>
  );
};

/* ----------------------------------------------------- Kinetic Word Reveal */
const KineticLine: React.FC<{
  text: string;
  start: number;
  size: number;
  weight?: number;
  color?: string;
  gradient?: boolean;
  letterSpacing?: number;
}> = ({
  text,
  start,
  size,
  weight = 700,
  color = "#ffffff",
  gradient = false,
  letterSpacing = -1.6,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({
    frame: Math.max(0, frame - start),
    fps,
    config: { damping: 16, stiffness: 120, mass: 0.85 },
  });
  const y = interpolate(s, [0, 1], [54, 0]);
  const opacity = interpolate(s, [0, 0.6], [0, 1], {
    extrapolateRight: "clamp",
  });

  return (
    <div style={{ overflow: "hidden", paddingBottom: 8 }}>
      <div
        style={{
          transform: `translateY(${y}px)`,
          opacity,
          fontFamily: FONT,
          fontSize: size,
          fontWeight: weight,
          lineHeight: 1.06,
          letterSpacing,
          ...(gradient
            ? {
                background:
                  "linear-gradient(95deg, #c7a6f7 0%, #7db2ff 48%, #5ce1c9 100%)",
                WebkitBackgroundClip: "text",
                WebkitTextFillColor: "transparent",
              }
            : { color }),
        }}
      >
        {text}
      </div>
    </div>
  );
};

/* --------------------------------------------------- Scene 1: Brand Hook */
const SceneHook: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const exitOpacity = interpolate(frame, [90, 105], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const ringScale = interpolate(frame, [0, 105], [0.7, 1.38], {
    easing: Easing.out(Easing.cubic),
  });
  const ringOpacity = interpolate(frame, [0, 20, 85, 105], [0, 0.4, 0.2, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const pillS = spring({
    frame: Math.max(0, frame - 42),
    fps,
    config: { damping: 15, stiffness: 115 },
  });

  return (
    <AbsoluteFill
      style={{
        opacity: exitOpacity,
        alignItems: "center",
        justifyContent: "center",
        flexDirection: "column",
        textAlign: "center",
      }}
    >
      {/* Pulsing radar ring */}
      <div
        style={{
          position: "absolute",
          width: 520,
          height: 520,
          borderRadius: "50%",
          border: "1.5px solid rgba(111,159,230,0.45)",
          transform: `scale(${ringScale})`,
          opacity: ringOpacity,
        }}
      />
      <div
        style={{
          position: "absolute",
          width: 720,
          height: 720,
          borderRadius: "50%",
          border: "1px solid rgba(79,195,176,0.3)",
          transform: `scale(${ringScale * 0.92})`,
          opacity: ringOpacity * 0.7,
        }}
      />

      <div style={{ marginBottom: 28 }}>
        <AnimatedLogoMark size={118} delay={2} />
      </div>

      <div
        style={{
          fontFamily: MONO,
          fontSize: 16,
          letterSpacing: 4,
          textTransform: "uppercase",
          color: "#8fead9",
          marginBottom: 18,
          opacity: interpolate(frame, [10, 24], [0, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }),
        }}
      >
        On-Site Closed-Loop Recycling
      </div>

      <KineticLine text="Turn M-Sand Sludge" start={12} size={86} />
      <KineticLine
        text="Into Certified Blocks."
        start={24}
        size={92}
        gradient
      />

      <div
        style={{
          marginTop: 34,
          transform: `translateY(${interpolate(pillS, [0, 1], [20, 0])}px)`,
          opacity: pillS,
          fontFamily: FONT,
          fontSize: 26,
          color: "#c8cee2",
          maxWidth: 920,
          lineHeight: 1.45,
        }}
      >
        MineLoop converts settling-pit sludge into{" "}
        <strong style={{ color: "#ffffff" }}>graded reusable water</strong> and{" "}
        <strong style={{ color: "#ffffff" }}>
          strength-verified building blocks
        </strong>
        .
      </div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------- Scene 2: Two Outputs Flow */
const OutputCard: React.FC<{
  index: number;
  start: number;
  tag: string;
  title: string;
  accent: string;
  accentSoft: string;
  children: React.ReactNode;
}> = ({ index, start, tag, title, accent, accentSoft, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({
    frame: Math.max(0, frame - start),
    fps,
    config: { damping: 16, stiffness: 115, mass: 0.9 },
  });
  const x = interpolate(s, [0, 1], [index === 0 ? -70 : 70, 0]);

  return (
    <div
      style={{
        flex: 1,
        transform: `translateX(${x}px) scale(${interpolate(s, [0, 1], [0.94, 1])})`,
        opacity: s,
        borderRadius: 30,
        padding: 40,
        background:
          "linear-gradient(155deg, rgba(255,255,255,0.09) 0%, rgba(255,255,255,0.03) 100%)",
        border: `1px solid ${accentSoft}`,
        boxShadow: "0 30px 70px rgba(0,0,0,0.38)",
        backdropFilter: "blur(16px)",
        display: "flex",
        flexDirection: "column",
        gap: 22,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          alignSelf: "flex-start",
          padding: "7px 16px",
          borderRadius: 99,
          background: accentSoft,
          color: accent,
          fontFamily: MONO,
          fontSize: 13,
          fontWeight: 700,
          letterSpacing: 1.8,
          textTransform: "uppercase",
        }}
      >
        {tag}
      </div>
      <div
        style={{
          fontFamily: FONT,
          fontSize: 40,
          fontWeight: 700,
          color: "#ffffff",
          letterSpacing: -0.9,
          lineHeight: 1.12,
        }}
      >
        {title}
      </div>
      {children}
    </div>
  );
};

const SceneOutputs: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enterOpacity = interpolate(frame, [0, 14], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const exitOpacity = interpolate(frame, [106, 120], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Animated progress gauges
  const gradeProgress = spring({
    frame: Math.max(0, frame - 26),
    fps,
    config: { damping: 20, stiffness: 80 },
  });
  const stageIdx = Math.min(
    3,
    Math.floor(interpolate(frame, [28, 92], [0, 4], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }))
  );

  const waterGrades = [
    { label: "Grade A", use: "Plant M-sand washing", color: "#4d9bff", width: 88 },
    { label: "Grade B", use: "Dust suppression & block curing", color: "#4fc3b0", width: 64 },
    { label: "Grade C", use: "Recirculated for re-filtration", color: "#f48a4f", width: 34 },
  ];

  const blockStages = ["Pressed", "Curing", "Quality Test", "Released"];

  return (
    <AbsoluteFill
      style={{
        opacity: enterOpacity * exitOpacity,
        padding: "76px 104px",
        justifyContent: "center",
        gap: 44,
      }}
    >
      <div style={{ textAlign: "center" }}>
        <div
          style={{
            fontFamily: MONO,
            fontSize: 15,
            letterSpacing: 3.4,
            color: "#b89bf2",
            textTransform: "uppercase",
            marginBottom: 14,
          }}
        >
          One Loop · Two Traceable Outputs
        </div>
        <KineticLine
          text="Nothing Leaves Unaccounted For."
          start={4}
          size={64}
        />
      </div>

      <div style={{ display: "flex", gap: 36, alignItems: "stretch" }}>
        {/* Output 1: Graded Water */}
        <OutputCard
          index={0}
          start={14}
          tag="Output 01 · Optical Grading"
          title="Graded Reusable Water"
          accent="#8bc2ff"
          accentSoft="rgba(77,155,255,0.2)"
        >
          <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
            {waterGrades.map((g, i) => {
              const barS = interpolate(
                gradeProgress,
                [i * 0.12, 1],
                [0, 1],
                { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
              );
              return (
                <div key={g.label} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      fontSize: 19,
                      color: "#e6ebf8",
                    }}
                  >
                    <strong style={{ color: g.color }}>{g.label}</strong>
                    <span style={{ color: "#b6bfd6" }}>{g.use}</span>
                  </div>
                  <div
                    style={{
                      height: 12,
                      borderRadius: 99,
                      background: "rgba(255,255,255,0.08)",
                      overflow: "hidden",
                    }}
                  >
                    <div
                      style={{
                        height: "100%",
                        width: `${g.width * barS}%`,
                        borderRadius: 99,
                        background: g.color,
                        boxShadow: `0 0 18px ${g.color}88`,
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
          <div
            style={{
              marginTop: 8,
              fontFamily: MONO,
              fontSize: 14,
              color: "#98e9da",
              letterSpacing: 0.6,
            }}
          >
            FAIL-SAFE DEFAULT → AUTOMATIC GRADE C RECIRCULATION
          </div>
        </OutputCard>

        {/* Output 2: Quality-Certified Blocks */}
        <OutputCard
          index={1}
          start={20}
          tag="Output 02 · Release Gate"
          title="QR-Certified Blocks"
          accent="#8ff0df"
          accentSoft="rgba(79,195,176,0.2)"
        >
          <div
            style={{
              fontSize: 20,
              color: "#c5cce0",
              lineHeight: 1.5,
            }}
          >
            Dewatered mineral cake pressed into{" "}
            <strong style={{ color: "#fff" }}>cement</strong> or{" "}
            <strong style={{ color: "#fff" }}>geopolymer</strong> blocks, cured
            with recovered Grade B water.
          </div>

          {/* Animated stage pipeline */}
          <div style={{ display: "flex", gap: 10, marginTop: 6 }}>
            {blockStages.map((stage, i) => {
              const active = i <= stageIdx;
              const isFinal = i === 3 && active;
              return (
                <div
                  key={stage}
                  style={{
                    flex: 1,
                    padding: "16px 10px",
                    borderRadius: 16,
                    textAlign: "center",
                    fontSize: 15,
                    fontWeight: 700,
                    background: isFinal
                      ? "linear-gradient(135deg, #4fc3b0, #4d9bff)"
                      : active
                        ? "rgba(180,138,232,0.26)"
                        : "rgba(255,255,255,0.06)",
                    border: active
                      ? "1px solid rgba(255,255,255,0.32)"
                      : "1px solid rgba(255,255,255,0.08)",
                    color: isFinal ? "#0a1019" : active ? "#fff" : "#8992aa",
                    transition: "all 0.2s",
                  }}
                >
                  {stage}
                </div>
              );
            })}
          </div>

          <div
            style={{
              marginTop: 8,
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              padding: "14px 20px",
              borderRadius: 16,
              background: "rgba(255,255,255,0.06)",
              border: "1px solid rgba(255,255,255,0.1)",
            }}
          >
            <span style={{ fontSize: 18, color: "#fff", fontWeight: 600 }}>
              Every dispatched lot carries a QR Block Passport
            </span>
            <span
              style={{
                fontFamily: MONO,
                fontSize: 13,
                color: "#c7a6f7",
                fontWeight: 700,
              }}
            >
              RELEASED ONLY
            </span>
          </div>
        </OutputCard>
      </div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------- Floating Product Shot Scene */
const ShowcaseScene: React.FC<{
  image: string;
  scrollHeight: number;
  eyebrow: string;
  title: string;
  accent: string;
  chips: { label: string; x: number; y: number; delay: number }[];
  tiltDir: 1 | -1;
}> = ({ image, scrollHeight, eyebrow, title, accent, chips, tiltDir }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: { damping: 18, stiffness: 95, mass: 1.0 },
  });
  const exit = interpolate(frame, [106, 120], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const rotateY = interpolate(enter, [0, 1], [tiltDir * 14, tiltDir * -3]);
  const rotateX = interpolate(frame, [0, 120], [6, 1], {
    easing: Easing.out(Easing.cubic),
  });
  const scale = interpolate(frame, [0, 120], [0.9, 1.02], {
    easing: Easing.out(Easing.cubic),
  });
  const translateY = interpolate(enter, [0, 1], [70, 0]);
  const maxScroll = Math.max(0, (scrollHeight / 1920) * 1352 - 760);
  const imgScroll = interpolate(frame, [14, 108], [0, -maxScroll], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });

  return (
    <AbsoluteFill
      style={{
        opacity: enter * exit,
        alignItems: "center",
        justifyContent: "flex-start",
        paddingTop: 40,
      }}
    >
      {/* Top concise header */}
      <div style={{ textAlign: "center", marginBottom: 22, zIndex: 10 }}>
        <div
          style={{
            fontFamily: MONO,
            fontSize: 14,
            letterSpacing: 3,
            color: accent,
            textTransform: "uppercase",
            marginBottom: 6,
          }}
        >
          {eyebrow}
        </div>
        <div
          style={{
            fontFamily: FONT,
            fontSize: 46,
            fontWeight: 700,
            color: "#ffffff",
            letterSpacing: -1.1,
          }}
        >
          {title}
        </div>
      </div>

      {/* Perspective-tilted crisp screenshot */}
      <div
        style={{
          perspective: 1800,
          width: 1352,
          height: 760,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            width: 1352,
            height: 760,
            borderRadius: 22,
            overflow: "hidden",
            boxShadow: `0 45px 120px rgba(0,0,0,0.62), 0 0 0 1px rgba(255,255,255,0.22), 0 0 90px ${accent}33`,
            transform: `translateY(${translateY}px) scale(${scale}) rotateY(${rotateY}deg) rotateX(${rotateX}deg)`,
            transformStyle: "preserve-3d",
            background: "#f4f2f7",
          }}
        >
          <Img
            src={staticFile(image)}
            style={{
              width: 1352,
              height: "auto",
              display: "block",
              transform: `translateY(${imgScroll}px)`,
            }}
          />
        </div>
      </div>

      {/* Clean non-overlapping spring callout bar below the screenshot */}
      <div
        style={{
          marginTop: 32,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: 18,
          zIndex: 20,
        }}
      >
        {chips.map((c) => {
          const cs = spring({
            frame: Math.max(0, frame - c.delay),
            fps,
            config: { damping: 14, stiffness: 150 },
          });
          return (
            <div
              key={c.label}
              style={{
                transform: `scale(${interpolate(cs, [0, 1], [0.85, 1])}) translateY(${interpolate(cs, [0, 1], [16, 0])}px)`,
                opacity: cs,
                padding: "12px 24px",
                borderRadius: 99,
                background: "rgba(15, 18, 30, 0.9)",
                border: `1.5px solid ${accent}`,
                boxShadow: `0 16px 36px rgba(0,0,0,0.45), 0 0 26px ${accent}33`,
                color: "#ffffff",
                fontFamily: FONT,
                fontSize: 18,
                fontWeight: 600,
                display: "flex",
                alignItems: "center",
                gap: 10,
              }}
            >
              <span
                style={{
                  width: 9,
                  height: 9,
                  borderRadius: "50%",
                  background: accent,
                  boxShadow: `0 0 10px ${accent}`,
                }}
              />
              {c.label}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------- Scene 5: Closing CTA / Brand */
const SceneFinale: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const fadeIn = interpolate(frame, [0, 16], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const fadeOut = interpolate(frame, [120, 135], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const pulse = 1 + Math.sin(frame / 10) * 0.03;

  const badges = [
    "Offline-First Site Hub",
    "Fail-Safe Grade C Default",
    "QR Block Passport",
    "SMS & WhatsApp Updates",
  ];

  return (
    <AbsoluteFill
      style={{
        opacity: fadeIn * fadeOut,
        alignItems: "center",
        justifyContent: "center",
        flexDirection: "column",
        textAlign: "center",
        padding: 80,
      }}
    >
      <div style={{ marginBottom: 28 }}>
        <AnimatedLogoMark size={136} delay={4} />
      </div>

      <KineticLine text="MineLoop" start={10} size={112} gradient letterSpacing={-3} />
      <KineticLine
        text="From Settling Pit to Certified Block."
        start={22}
        size={46}
        weight={600}
        color="#e9edf8"
        letterSpacing={-0.8}
      />

      <div
        style={{
          marginTop: 42,
          display: "flex",
          gap: 16,
          flexWrap: "wrap",
          justifyContent: "center",
        }}
      >
        {badges.map((b, i) => {
          const bs = spring({
            frame: Math.max(0, frame - 34 - i * 6),
            fps,
            config: { damping: 14, stiffness: 140 },
          });
          return (
            <div
              key={b}
              style={{
                opacity: bs,
                transform: `translateY(${interpolate(bs, [0, 1], [18, 0])}px)`,
                padding: "13px 24px",
                borderRadius: 99,
                background: "rgba(255,255,255,0.08)",
                border: "1px solid rgba(255,255,255,0.18)",
                color: "#f2f5ff",
                fontFamily: FONT,
                fontSize: 20,
                fontWeight: 500,
              }}
            >
              {b}
            </div>
          );
        })}
      </div>

      <div
        style={{
          marginTop: 50,
          transform: `scale(${pulse})`,
          padding: "18px 46px",
          borderRadius: 99,
          background: "linear-gradient(95deg, #b48ae8 0%, #6f9fe6 52%, #4fc3b0 100%)",
          color: "#090c16",
          fontFamily: FONT,
          fontSize: 24,
          fontWeight: 700,
          boxShadow: "0 20px 60px rgba(111,159,230,0.45)",
          opacity: spring({
            frame: Math.max(0, frame - 54),
            fps,
            config: { damping: 16, stiffness: 120 },
          }),
        }}
      >
        Close the Loop on Every Batch
      </div>
    </AbsoluteFill>
  );
};

/* ----------------------------------------------------------- Main Timeline */
export const MineLoopPromo: React.FC = () => {
  return (
    <AbsoluteFill style={{ fontFamily: FONT }}>
      <AmbientBackdrop />

      {/* 0–3.5s (105 frames): Brand hook */}
      <Sequence from={0} durationInFrames={105}>
        <SceneHook />
      </Sequence>

      {/* 3.5–7.5s (120 frames): Two traceable outputs */}
      <Sequence from={105} durationInFrames={120}>
        <SceneOutputs />
      </Sequence>

      {/* 7.5–11.5s (120 frames): CRM Dashboard 3D showcase */}
      <Sequence from={225} durationInFrames={120}>
        <ShowcaseScene
          image="dashboard.png"
          scrollHeight={1100}
          eyebrow="Custom Traceability CRM"
          title="Every Batch. Every Test. One Workspace."
          accent="#b48ae8"
          tiltDir={-1}
          chips={[
            { label: "Graded Water Split", x: 110, y: 245, delay: 18 },
            { label: "Quality Release Gate", x: 1470, y: 460, delay: 30 },
            { label: "Live Site Feed", x: 120, y: 820, delay: 42 },
          ]}
        />
      </Sequence>

      {/* 11.5–15.5s (120 frames): Site Hubs Overview 3D showcase */}
      <Sequence from={345} durationInFrames={120}>
        <ShowcaseScene
          image="overview.png"
          scrollHeight={1080}
          eyebrow="Site Hubs & Edge Monitoring"
          title="Real-Time Station Health. Built for Quarries."
          accent="#4fc3b0"
          tiltDir={1}
          chips={[
            { label: "Station 1 · Dewatering", x: 110, y: 310, delay: 18 },
            { label: "Station 2 · Optical Grading", x: 1440, y: 250, delay: 28 },
            { label: "Station 3 · Pit Control", x: 1460, y: 740, delay: 38 },
          ]}
        />
      </Sequence>

      {/* 15.5–20s (135 frames): Closing Hero & CTA */}
      <Sequence from={465} durationInFrames={135}>
        <SceneFinale />
      </Sequence>
    </AbsoluteFill>
  );
};
