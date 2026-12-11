import type { BlockStatus } from "@/lib/types";

const STATUS_STYLES: Record<BlockStatus, string> = {
  Pressed: "bg-[#eeece5] text-[#2e312d] border-[#cfc9bc]",
  Curing: "bg-[#fbf3e4] text-[#8a510c] border-[#e7cfa0]",
  PendingTest: "bg-[#e7f3f5] text-[#0b565e] border-[#b4dce0]",
  Released: "bg-[#e5f4ec] text-[#175438] border-[#a8d8bf]",
  Held: "bg-[#fbeae7] text-[#962f21] border-[#e6b6ae]",
  Dispatched: "bg-[#181a18] text-[#ffffff] border-[#181a18]",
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
