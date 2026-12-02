import type { Schemas } from "@/lib/api";
import { formatBytes } from "./format";

export function QuotaBar({ quota }: { quota: Schemas["QuotaOut"] }) {
  const pct = Math.min(100, Math.round((quota.used_bytes / quota.quota_bytes) * 100));
  return (
    <div>
      <div className="flex justify-between text-sm text-neutral-600">
        <span>Miejsce na nagrania</span>
        <span>
          {formatBytes(quota.used_bytes)} z {formatBytes(quota.quota_bytes)}
        </span>
      </div>
      <div className="mt-1 h-2 overflow-hidden rounded-full bg-neutral-200">
        <div
          className={`h-full ${pct >= 90 ? "bg-red-500" : "bg-emerald-600"}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
