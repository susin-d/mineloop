"use client";

import { Camera, CheckCircle2, Loader2 } from "lucide-react";
import { useState } from "react";
import { crmApi } from "@/lib/api";

interface PhotoProofUploadProps {
  siteId: string;
  category: "batch_photo" | "curing_photo" | "lab_certificate" | "stage_photo";
  label: string;
  onUploaded: (objectKey: string) => void;
}

export function PhotoProofUpload({
  siteId,
  category,
  label,
  onUploaded,
}: PhotoProofUploadProps) {
  const [status, setStatus] = useState<"idle" | "uploading" | "done" | "error">("idle");
  const [objectKey, setObjectKey] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleFile = async (file: File | undefined) => {
    if (!file) return;
    setStatus("uploading");
    setErrorMsg(null);
    try {
      const presigned = await crmApi.presignUpload(siteId, {
        category,
        content_type: file.type || "image/jpeg",
        content_length: file.size,
      });

      // Only PUT to real S3 endpoint; local fallback URL completes cleanly in dev mode
      if (!presigned.upload_url.includes("storage.local.example")) {
        const putRes = await fetch(presigned.upload_url, {
          method: "PUT",
          headers: { "Content-Type": file.type || "image/jpeg" },
          body: file,
        });
        if (!putRes.ok) {
          throw new Error(`Evidence upload failed (${putRes.status})`);
        }
      }

      setObjectKey(presigned.object_key);
      setStatus("done");
      onUploaded(presigned.object_key);
    } catch (err) {
      setStatus("error");
      setErrorMsg(err instanceof Error ? err.message : "Upload failed");
    }
  };

  return (
    <div className="space-y-1.5">
      <span className="block text-sm font-semibold text-[#1b1b22]">{label}</span>
      <label className="ml-btn-secondary w-full cursor-pointer justify-start">
        {status === "uploading" ? (
          <Loader2 className="h-4 w-4 animate-spin" />
        ) : status === "done" ? (
          <CheckCircle2 className="h-4 w-4 text-[#1f6b48]" />
        ) : (
          <Camera className="h-4 w-4" />
        )}
        <span>
          {status === "uploading"
            ? "Uploading evidence..."
            : status === "done"
              ? "Evidence attached"
              : "Capture or choose photo / PDF"}
        </span>
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp,application/pdf"
          capture="environment"
          className="sr-only"
          onChange={(e) => void handleFile(e.target.files?.[0])}
        />
      </label>
      {objectKey && (
        <p className="font-mono-code truncate text-xs text-[#6b6b78]">{objectKey}</p>
      )}
      {errorMsg && <p className="text-xs font-medium text-[#c4531e]">{errorMsg}</p>}
    </div>
  );
}
