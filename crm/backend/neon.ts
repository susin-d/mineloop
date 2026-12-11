// MineLoop CRM — Declarative Neon Configuration (PostgreSQL DB Only, D-22)
// Region: aws-ap-southeast-1 (Singapore) for Indian quarry latency.
// Auth is handled natively by FastAPI (PBKDF2 + HttpOnly JWT cookies);
// evidence files use any S3-compatible bucket via S3_* env vars.
import { defineConfig } from "@neon/config/v1";

export default defineConfig({
  branch: (branch) => {
    if (branch.exists) {
      return {};
    }
    if (branch.name.startsWith("dev-") || branch.name.startsWith("pr-")) {
      return {
        ttl: "7d",
        postgres: {
          computeSettings: {
            autoscalingLimitMinCu: 0.25,
            autoscalingLimitMaxCu: 1,
            suspendTimeout: "5m",
          },
        },
      };
    }
    return {};
  },
});
