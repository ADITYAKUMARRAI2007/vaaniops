export function SourceBadge({ source }: { source: "live" | "cached" | "recorded" }) {
  const cls = source === "live" ? "live" : source === "cached" ? "cached" : "warn";
  const label = source === "live" ? "LIVE" : source === "cached" ? "CACHED" : "RECORDED";
  return <span className={`pill ${cls}`}>{label}</span>;
}
