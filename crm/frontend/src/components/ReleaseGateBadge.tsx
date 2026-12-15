import type { BlockStatus } from "@/lib/types";

const STATUS_STYLES: Record<BlockStatus, string> = {
  Pressed: "bg-[#f3f1f7] text-[#2e2e38] border-[#d9d5e2]",
  Curing: "bg-[#fbf3e4] text-[#8a510c] border-[#e7cfa0]",
  PendingTest: "bg-[#e8f1fc] text-[#1a4f94] border-[#bcd6f5]",
  Released: "bg-[#e5f4ec] text-[#175438] border-[#a8d8bf]",
  Held: "bg-[#fbeae7] text-[#962f21] border-[#e6b6ae]",
  Dispatched: "bg-[#1b1b22] text-[#ffffff] border-[#1b1b22]",
};

export function ReleaseGateBadge({ status }: { status: BlockStatus }) {
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2.5 py-1 text-xs font-semibold tracking-wide ${STATUS_STYLES[status]}`}
    >
      {status === "PendingTest" ? "Pending Test" : status}
    </span>
  );
}
