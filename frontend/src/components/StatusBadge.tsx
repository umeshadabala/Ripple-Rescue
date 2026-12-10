interface StatusBadgeProps {
  value: string;
}

const TONE_MAP: Record<string, string> = {
  CRITICAL: "bg-[#DC2626]/15 text-[#F87171] border-[#DC2626]/40",
  FAILED: "bg-[#DC2626]/15 text-[#F87171] border-[#DC2626]/40",
  REJECTED: "bg-[#DC2626]/15 text-[#F87171] border-[#DC2626]/40",
  UNAVAILABLE: "bg-[#DC2626]/15 text-[#F87171] border-[#DC2626]/40",

  HIGH: "bg-[#D97706]/15 text-[#FBBF24] border-[#D97706]/40",
  DEGRADED: "bg-[#D97706]/15 text-[#FBBF24] border-[#D97706]/40",
  PENDING_APPROVAL: "bg-[#D97706]/15 text-[#FBBF24] border-[#D97706]/40",
  MODERATE: "bg-[#D97706]/15 text-[#FBBF24] border-[#D97706]/40",
  MONITORING: "bg-[#D97706]/15 text-[#FBBF24] border-[#D97706]/40",
  ACTIVE: "bg-[#EA580C]/15 text-[#FB923C] border-[#EA580C]/40",

  APPROVED: "bg-[#0284C7]/15 text-[#38BDF8] border-[#0284C7]/40",
  ASSIGNED: "bg-[#0284C7]/15 text-[#38BDF8] border-[#0284C7]/40",
  DISPATCHED: "bg-[#0284C7]/15 text-[#38BDF8] border-[#0284C7]/40",
  IN_TRANSIT: "bg-[#EA580C]/15 text-[#FB923C] border-[#EA580C]/40",
  EN_ROUTE: "bg-[#EA580C]/15 text-[#FB923C] border-[#EA580C]/40",
  RUNNING: "bg-[#38BDF8]/15 text-[#38BDF8] border-[#38BDF8]/40",

  COMPLETED: "bg-[#16A34A]/15 text-[#4ADE80] border-[#16A34A]/40",
  AVAILABLE: "bg-[#16A34A]/15 text-[#4ADE80] border-[#16A34A]/40",
  DELIVERED: "bg-[#16A34A]/15 text-[#4ADE80] border-[#16A34A]/40",
  RESOLVED: "bg-[#16A34A]/15 text-[#4ADE80] border-[#16A34A]/40",
  LOW: "bg-[#16A34A]/15 text-[#4ADE80] border-[#16A34A]/40",
};

export function StatusBadge({ value }: StatusBadgeProps) {
  const normalized = value.toUpperCase();
  const classes = TONE_MAP[normalized] ?? "bg-[#161C2A] text-[#94A3B8] border-[#232A3B]";

  return (
    <span
      className={`inline-flex items-center px-1.5 py-0.5 rounded border font-mono text-[10px] font-semibold tracking-wide uppercase whitespace-nowrap ${classes}`}
    >
      {normalized.replace(/_/g, " ")}
    </span>
  );
}
