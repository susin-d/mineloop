import React from "react";
import { Composition } from "remotion";
import { MineLoopDemo } from "./MineLoopDemo";
import { MineLoopPromo } from "./MineLoopPromo";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="MineLoopDemo"
        component={MineLoopDemo}
        durationInFrames={450}
        fps={30}
        width={1920}
        height={1080}
      />
      <Composition
        id="MineLoopPromo"
        component={MineLoopPromo}
        durationInFrames={600}
        fps={30}
        width={1920}
        height={1080}
      />
    </>
  );
};
