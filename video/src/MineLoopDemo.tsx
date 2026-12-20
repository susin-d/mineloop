import React from "react";
import {
  AbsoluteFill,
  Easing,
  Img,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
} from "remotion";
import meta from "../public/meta.json";

type PageKey = "landing" | "dashboard" | "overview";

const VIEWPORT_WIDTH = 1920;
const VIEWPORT_HEIGHT = 1080;

interface PageSceneProps {
  image: string;
  scrollHeight: number;
  maxScrollRatio: number;
  fadeInFrames?: number;
  holdBeforeScroll?: number;
  holdAfterScroll?: number;
  durationInFrames: number;
}

const PageScene: React.FC<PageSceneProps> = ({
  image,
  scrollHeight,
  maxScrollRatio,
  fadeInFrames = 0,
  holdBeforeScroll = 18,
  holdAfterScroll = 18,
  durationInFrames,
}) => {
  const frame = useCurrentFrame();

  const opacity =
    fadeInFrames > 0
      ? interpolate(frame, [0, fadeInFrames], [0, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.inOut(Easing.ease),
        })
      : 1;

  const maxAvailableScroll = Math.max(0, scrollHeight - VIEWPORT_HEIGHT);
  const targetScroll = maxAvailableScroll * maxScrollRatio;

  const scrollY =
    targetScroll > 0
      ? interpolate(
          frame,
          [holdBeforeScroll, durationInFrames - holdAfterScroll],
          [0, -targetScroll],
          {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.inOut(Easing.cubic),
          }
        )
      : 0;

  return (
    <AbsoluteFill
      style={{
        opacity,
        overflow: "hidden",
        background: "#f4f2f7",
      }}
    >
      <Img
        src={staticFile(image)}
        style={{
          width: VIEWPORT_WIDTH,
          height: "auto",
          display: "block",
          transform: `translateY(${scrollY}px)`,
        }}
      />
    </AbsoluteFill>
  );
};

export const MineLoopDemo: React.FC = () => {
  const dims = meta as Record<
    PageKey,
    { scrollWidth: number; scrollHeight: number }
  >;

  return (
    <AbsoluteFill style={{ background: "#f4f2f7" }}>
      {/* 0–5s: Landing page */}
      <Sequence from={0} durationInFrames={162}>
        <PageScene
          image="landing.png"
          scrollHeight={dims.landing.scrollHeight}
          maxScrollRatio={0.34}
          fadeInFrames={0}
          holdBeforeScroll={20}
          holdAfterScroll={20}
          durationInFrames={150}
        />
      </Sequence>

      {/* 5–10s: CRM Dashboard */}
      <Sequence from={150} durationInFrames={162}>
        <PageScene
          image="dashboard.png"
          scrollHeight={dims.dashboard.scrollHeight}
          maxScrollRatio={1.0}
          fadeInFrames={12}
          holdBeforeScroll={20}
          holdAfterScroll={20}
          durationInFrames={150}
        />
      </Sequence>

      {/* 10–15s: Site Hubs Overview */}
      <Sequence from={300} durationInFrames={150}>
        <PageScene
          image="overview.png"
          scrollHeight={dims.overview.scrollHeight}
          maxScrollRatio={1.0}
          fadeInFrames={12}
          holdBeforeScroll={20}
          holdAfterScroll={20}
          durationInFrames={150}
        />
      </Sequence>
    </AbsoluteFill>
  );
};
