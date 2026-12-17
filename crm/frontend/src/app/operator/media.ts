import jsQR from "jsqr";

type Recognition = {
  lang: string;
  onresult: (e: { results: { transcript: string }[][] }) => void;
  onend: () => void;
  onerror: () => void;
  start: () => void;
  abort: () => void;
};
type Browser = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
export function recognize(
  lang: string,
  done: (s: string) => void,
  fail: () => void,
) {
  const w = window as Browser;
  const Engine = w.SpeechRecognition || w.webkitSpeechRecognition;
  if (!Engine) {
    fail();
    return;
  }
  const mic = new Engine();
  mic.lang = lang;
  let active = true;
  mic.onresult = (e) => {
    if (active) {
      active = false;
      done(e.results[0][0].transcript);
    }
  };
  mic.onend = mic.onerror = () => {
    if (active) {
      active = false;
      fail();
    }
  };
  try {
    mic.start();
  } catch {
    mic.onerror();
  }
  return () => {
    active = false;
    mic.abort();
  };
}

export function speak(text: string, lang: string, after?: () => void) {
  if (!window.speechSynthesis) return;
  window.speechSynthesis.cancel();
  const speech = new SpeechSynthesisUtterance(text);
  speech.lang = lang;
  if (after) speech.onend = after;
  window.speechSynthesis.speak(speech);
}

export async function camera(
  video: HTMLVideoElement,
  scan: boolean,
  signal: AbortSignal,
) {
  const stream = await navigator.mediaDevices.getUserMedia({
    video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 } },
    audio: false,
  });
  const stop = () => stream.getTracks().forEach((t) => t.stop());
  signal.addEventListener("abort", stop, { once: true });
  try {
    signal.throwIfAborted();
    video.srcObject = stream;
    await video.play();
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d", { willReadFrequently: true })!;
    const end = Date.now() + 20000;
    do {
      await new Promise((r) => setTimeout(r, scan ? 180 : 1100));
      signal.throwIfAborted();
      const scale = Math.min(
        1,
        1440 / Math.max(video.videoWidth, video.videoHeight),
      );
      canvas.width = video.videoWidth * scale;
      canvas.height = video.videoHeight * scale;
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      if (!scan) return canvas.toDataURL("image/jpeg", 0.85).split(",")[1];
      const qr = jsQR(
        ctx.getImageData(0, 0, canvas.width, canvas.height).data,
        canvas.width,
        canvas.height,
      );
      if (qr)
        return qr.data
          .trim()
          .split(/[?#]/)[0]
          .split("/")
          .filter(Boolean)
          .pop()!;
    } while (Date.now() < end);
    throw Error("QR");
  } finally {
    stop();
    video.srcObject = null;
  }
}

export async function jpeg(file: File) {
  const image = await createImageBitmap(file);
  const canvas = document.createElement("canvas");
  const scale = Math.min(1, 1440 / Math.max(image.width, image.height));
  canvas.width = image.width * scale;
  canvas.height = image.height * scale;
  canvas.getContext("2d")!.drawImage(image, 0, 0, canvas.width, canvas.height);
  image.close();
  return canvas.toDataURL("image/jpeg", 0.85).split(",")[1];
}
