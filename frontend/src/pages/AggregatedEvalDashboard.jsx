import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import api from "../api/client";
import {
  ArrowLeft,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Clock3,
  Database,
  FileSearch,
  Globe2,
  Languages,
  Leaf,
  RefreshCw,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";

const C = {
  forest: "#1F3D2B",
  forest2: "#2F6B3E",
  cream: "#F2EBDD",
  paper: "#FAF8F1",
  brass: "#C97A2B",
  brassSoft: "#F4E8CB",
  line: "#D8D0BA",
  ink: "#26312A",
  muted: "#817A63",
  muted2: "#9C9679",
  danger: "#7A2E2E",
  dangerSoft: "#F6E8E6",
};

const pageIn = {
  hidden: { opacity: 0, y: 18 },
  show: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1] },
  },
};

const listIn = {
  hidden: {},
  show: { transition: { staggerChildren: 0.045 } },
};

const rowIn = {
  hidden: { opacity: 0, y: 8 },
  show: { opacity: 1, y: 0, transition: { duration: 0.28 } },
};

function formatPct(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `${(Number(value) * 100).toFixed(1)}%`;
}

function formatNumber(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toFixed(digits);
}

function prettyLabel(value) {
  if (value === null || value === undefined || value === "") return "Unknown";
  return String(value)
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (m) => m.toUpperCase());
}

function BreakdownCard({ title, icon: Icon, entries, accent = C.forest2 }) {
  const normalized = Object.entries(entries || {}).sort((a, b) => Number(b[1]) - Number(a[1]));
  const max = Math.max(...normalized.map(([, count]) => Number(count)), 1);

  return (
    <section
      className="rounded-2xl border p-5 shadow-[0_8px_30px_rgba(31,61,43,.035)]"
      style={{ borderColor: C.line, background: C.paper }}
    >
      <div className="mb-5 flex items-center justify-between gap-3">
        <div>
          <div className="mb-1 flex items-center gap-2 text-[9px] font-bold tracking-[.16em]" style={{ color: C.muted }}>
            <Icon size={13} style={{ color: accent }} />
            BREAKDOWN
          </div>
          <h2 className="font-['Newsreader'] text-xl font-semibold" style={{ color: C.ink }}>
            {title}
          </h2>
        </div>
        <span className="font-mono text-[9px] uppercase tracking-[.12em]" style={{ color: C.muted2 }}>
          {normalized.length} groups
        </span>
      </div>

      {normalized.length === 0 ? (
        <div className="rounded-xl border border-dashed py-9 text-center font-mono text-[10px] uppercase tracking-[.14em]" style={{ borderColor: C.line, color: C.muted2 }}>
          No evaluation data
        </div>
      ) : (
        <motion.div variants={listIn} initial="hidden" animate="show" className="space-y-3">
          {normalized.slice(0, 8).map(([label, count]) => {
            const numericCount = Number(count) || 0;
            const width = Math.max(5, (numericCount / max) * 100);
            return (
              <motion.div variants={rowIn} key={label}>
                <div className="mb-1.5 flex items-center justify-between gap-3">
                  <span className="min-w-0 truncate text-xs font-medium" style={{ color: C.ink }}>
                    {prettyLabel(label)}
                  </span>
                  <span className="shrink-0 font-mono text-[10px]" style={{ color: C.muted }}>
                    {numericCount}
                  </span>
                </div>
                <div className="h-2 overflow-hidden rounded-full" style={{ background: "#E8E2D3" }}>
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${width}%` }}
                    transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
                    className="h-full rounded-full"
                    style={{ background: accent }}
                  />
                </div>
              </motion.div>
            );
          })}
        </motion.div>
      )}
    </section>
  );
}

function MetricCard({ eyebrow, value, label, icon: Icon, tone = "green", detail }) {
  const toneMap = {
    green: { accent: C.forest2, soft: "#E8F0E9" },
    brass: { accent: C.brass, soft: C.brassSoft },
    danger: { accent: C.danger, soft: C.dangerSoft },
    neutral: { accent: C.muted, soft: "#ECE9DF" },
  };
  const t = toneMap[tone];

  return (
    <motion.div
      variants={rowIn}
      className="relative overflow-hidden rounded-2xl border p-5"
      style={{ borderColor: C.line, background: C.paper }}
    >
      <div className="absolute right-4 top-4 grid h-9 w-9 place-items-center rounded-xl" style={{ background: t.soft, color: t.accent }}>
        <Icon size={16} />
      </div>
      <div className="text-[9px] font-bold tracking-[.16em]" style={{ color: C.muted }}>
        {eyebrow}
      </div>
      <div className="mt-5 font-mono text-3xl font-semibold tracking-tight" style={{ color: C.ink }}>
        {value}
      </div>
      <div className="mt-1 text-sm font-semibold" style={{ color: C.ink }}>
        {label}
      </div>
      {detail && (
        <div className="mt-2 text-[10px] leading-4" style={{ color: C.muted }}>
          {detail}
        </div>
      )}
    </motion.div>
  );
}

export default function AggregatedEvalDashboard() {
  const navigate = useNavigate();
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const fetchSummary = async (showRefresh = false) => {
    try {
      if (showRefresh) {
        setRefreshing(true);
      } else if (!loading) {
        setLoading(true);
      }
      setError("");
      const response = await api.get("/api/eval/summary");
      setSummary(response || {});
    } catch (err) {
      console.error("Failed to load evaluation summary:", err);
      setError(err?.message || "Unable to load evaluation summary.");
      setSummary(null);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  const answeredQueries = useMemo(() => {
    if (!summary) return 0;
    return Math.max(0, Number(summary.total_queries || 0) - Number(summary.abstained || 0));
  }, [summary]);

  const confidence = summary?.avg_confidence_score;
  const abstention = summary?.abstention_rate;

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center" style={{ background: C.cream, color: C.ink, fontFamily: "IBM Plex Sans, sans-serif" }}>
        <div className="flex flex-col items-center gap-4">
          <div className="h-8 w-8 animate-spin rounded-full border-2" style={{ borderColor: C.line, borderTopColor: C.forest2 }} />
          <span className="text-[10px] font-semibold tracking-[.18em]" style={{ color: C.muted }}>
            LOADING AGGREGATED EVALUATION
          </span>
        </div>
      </div>
    );
  }

  return (
    <div
      className="min-h-screen overflow-x-hidden"
      style={{ background: C.cream, color: C.ink, fontFamily: "IBM Plex Sans, sans-serif" }}
    >
      <header className="sticky top-0 z-40 flex h-[82px] items-center justify-between border-b px-5 md:px-8" style={{ borderColor: C.line, background: "rgba(250,248,241,.96)", backdropFilter: "blur(16px)" }}>
        <div className="flex items-center gap-4">
          <button
            onClick={() => navigate("/research")}
            className="grid h-9 w-9 place-items-center rounded-lg border bg-white transition hover:bg-[#F4E8CB]"
            style={{ borderColor: C.line }}
            aria-label="Back to research"
          >
            <ArrowLeft size={16} />
          </button>

          <div className="flex items-center gap-3">
            <div className="grid h-9 w-9 place-items-center rounded-full" style={{ background: C.forest, color: C.paper }}>
              <Leaf size={16} />
            </div>
            <div>
              <div className="text-[9px] font-bold tracking-[.16em]" style={{ color: C.muted }}>
                INTERNAL EVALUATION
              </div>
              <h1 className="font-['Newsreader'] text-xl font-semibold leading-none" style={{ color: C.ink }}>
                Evaluation overview
              </h1>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => fetchSummary(true)}
            disabled={refreshing}
            className="hidden items-center gap-2 rounded-lg border px-3 py-2 text-[10px] font-bold tracking-[.1em] transition hover:bg-white disabled:opacity-50 sm:flex"
            style={{ borderColor: C.line, color: C.muted }}
          >
            <RefreshCw size={13} className={refreshing ? "animate-spin" : ""} />
            REFRESH
          </button>
          <button
            onClick={() => navigate("/eval")}
            className="flex items-center gap-2 rounded-lg px-3.5 py-2.5 text-[10px] font-bold tracking-[.1em] text-white transition hover:-translate-y-0.5"
            style={{ background: C.forest }}
          >
            EVAL BY SESSION
            <ArrowRight size={13} />
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 py-8 md:px-8 md:py-10">
        <motion.div variants={pageIn} initial="hidden" animate="show">
          <div className="flex flex-col justify-between gap-6 md:flex-row md:items-end">
            <div className="max-w-3xl">
              <div className="mb-2 flex items-center gap-2 text-[9px] font-bold tracking-[.18em]" style={{ color: C.brass }}>
                <BarChart3 size={13} />
                SYSTEM-WIDE QUALITY SIGNALS
              </div>
              <h2 className="font-['Newsreader'] text-4xl font-semibold tracking-tight md:text-5xl" style={{ color: C.ink }}>
                How is the research system performing overall?
              </h2>
              <p className="mt-4 max-w-2xl text-sm leading-6" style={{ color: C.muted }}>
                A single bird’s-eye view of the evaluation log. Start here for trends and distribution, then drill into a session and finally an individual query.
              </p>
            </div>

            <div className="rounded-2xl border px-4 py-3 md:min-w-[210px]" style={{ borderColor: C.line, background: C.paper }}>
              <div className="text-[9px] font-bold tracking-[.15em]" style={{ color: C.muted }}>
                ACTIVE DATA SCOPE
              </div>
              <div className="mt-1 flex items-center gap-2 font-mono text-sm font-semibold" style={{ color: C.ink }}>
                <Database size={14} style={{ color: C.forest2 }} />
                Development evaluation log
              </div>
              <div className="mt-1 text-[10px]" style={{ color: C.muted2 }}>
                Demo-cache rows included
              </div>
            </div>
          </div>
        </motion.div>

        {error ? (
          <div className="mt-8 rounded-2xl border p-5" style={{ borderColor: `${C.danger}40`, background: C.dangerSoft }}>
            <div className="flex items-start gap-3">
              <TriangleAlert size={17} style={{ color: C.danger, marginTop: 2 }} />
              <div>
                <div className="text-sm font-semibold" style={{ color: C.danger }}>
                  Evaluation summary unavailable
                </div>
                <div className="mt-1 text-xs leading-5" style={{ color: C.danger }}>
                  {error}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <>
            <motion.section variants={listIn} initial="hidden" animate="show" className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <MetricCard
                eyebrow="VOLUME"
                value={summary?.total_queries ?? 0}
                label="Evaluated queries"
                icon={FileSearch}
                detail={`${answeredQueries} answered · ${summary?.abstained ?? 0} abstained`}
              />
              <MetricCard
                eyebrow="CONFIDENCE"
                value={formatPct(confidence)}
                label="Average confidence"
                icon={ShieldCheck}
                tone={confidence !== null && confidence !== undefined && Number(confidence) >= 0.7 ? "green" : "brass"}
                detail="Average among non-abstained queries"
              />
              <MetricCard
                eyebrow="SAFE ABSTENTION"
                value={formatPct(abstention)}
                label="Abstention rate"
                icon={CheckCircle2}
                tone={abstention !== null && abstention !== undefined && Number(abstention) <= 0.1 ? "green" : "brass"}
                detail={`${summary?.abstained ?? 0} queries abstained`}
              />
              <MetricCard
                eyebrow="PERFORMANCE"
                value={summary?.avg_latency_ms != null ? `${formatNumber(summary.avg_latency_ms)} ms` : "—"}
                label="Average latency"
                icon={Clock3}
                tone="neutral"
                detail="End-to-end query latency"
              />
            </motion.section>

            <motion.section variants={pageIn} initial="hidden" animate="show" className="mt-4 grid gap-4 lg:grid-cols-3">
              <div className="rounded-2xl border p-5" style={{ borderColor: C.line, background: C.paper }}>
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <div className="text-[9px] font-bold tracking-[.16em]" style={{ color: C.muted }}>
                      RETRIEVAL QUALITY
                    </div>
                    <div className="mt-1 font-['Newsreader'] text-xl font-semibold">Similarity profile</div>
                  </div>
                  <div className="grid h-9 w-9 place-items-center rounded-xl" style={{ background: "#E8F0E9", color: C.forest2 }}>
                    <FileSearch size={16} />
                  </div>
                </div>
                <div className="mt-5 grid grid-cols-3 gap-3">
                  <div className="rounded-xl border p-3" style={{ borderColor: C.line, background: "#FCFBF7" }}>
                    <div className="text-[9px] font-bold tracking-[.1em]" style={{ color: C.muted }}>MAX SIM</div>
                    <div className="mt-2 font-mono text-base font-semibold">{formatNumber(summary?.avg_max_similarity, 4)}</div>
                  </div>
                  <div className="rounded-xl border p-3" style={{ borderColor: C.line, background: "#FCFBF7" }}>
                    <div className="text-[9px] font-bold tracking-[.1em]" style={{ color: C.muted }}>MEAN SIM</div>
                    <div className="mt-2 font-mono text-base font-semibold">{formatNumber(summary?.avg_mean_similarity, 4)}</div>
                  </div>
                  <div className="rounded-xl border p-3" style={{ borderColor: C.line, background: "#FCFBF7" }}>
                    <div className="text-[9px] font-bold tracking-[.1em]" style={{ color: C.muted }}>RELEVANT</div>
                    <div className="mt-2 font-mono text-base font-semibold">{formatNumber(summary?.avg_relevant_chunks, 2)}</div>
                  </div>
                </div>
              </div>

              <div className="rounded-2xl border p-5" style={{ borderColor: C.line, background: C.paper }}>
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-[9px] font-bold tracking-[.16em]" style={{ color: C.muted }}>QUERY MIX</div>
                    <div className="mt-1 font-['Newsreader'] text-xl font-semibold">Jurisdiction coverage</div>
                  </div>
                  <Globe2 size={17} style={{ color: C.brass }} />
                </div>
                <div className="mt-5 flex flex-wrap gap-2">
                  {Object.entries(summary?.by_jurisdiction || {}).map(([key, value]) => (
                    <div key={key} className="rounded-xl border px-3 py-2" style={{ borderColor: C.line, background: "#FCFBF7" }}>
                      <div className="text-[9px] font-bold tracking-[.1em]" style={{ color: C.muted }}>{prettyLabel(key)}</div>
                      <div className="mt-1 font-mono text-sm font-semibold">{value}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-2xl border p-5" style={{ borderColor: C.line, background: C.paper }}>
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-[9px] font-bold tracking-[.16em]" style={{ color: C.muted }}>LANGUAGE MIX</div>
                    <div className="mt-1 font-['Newsreader'] text-xl font-semibold">Multilingual coverage</div>
                  </div>
                  <Languages size={17} style={{ color: C.forest2 }} />
                </div>
                <div className="mt-5 flex flex-wrap gap-2">
                  {Object.entries(summary?.by_language || {}).map(([key, value]) => (
                    <div key={key} className="rounded-xl border px-3 py-2" style={{ borderColor: C.line, background: "#FCFBF7" }}>
                      <div className="text-[9px] font-bold tracking-[.1em]" style={{ color: C.muted }}>{prettyLabel(key)}</div>
                      <div className="mt-1 font-mono text-sm font-semibold">{value}</div>
                    </div>
                  ))}
                </div>
              </div>
            </motion.section>

            <section className="mt-4 grid gap-4 lg:grid-cols-2">
              <BreakdownCard title="Formulation categories" icon={BarChart3} entries={summary?.by_formulation_category} />
              <BreakdownCard title="Languages" icon={Languages} entries={summary?.by_language} accent={C.brass} />
            </section>

            <motion.section variants={pageIn} initial="hidden" animate="show" className="mt-6 overflow-hidden rounded-2xl border" style={{ borderColor: C.line, background: C.forest }}>
              <div className="flex flex-col gap-5 p-6 md:flex-row md:items-center md:justify-between md:p-7">
                <div className="max-w-2xl">
                  <div className="text-[9px] font-bold tracking-[.17em]" style={{ color: "#B7C7B9" }}>
                    NEXT LEVEL OF INSPECTION
                  </div>
                  <h3 className="mt-2 font-['Newsreader'] text-3xl font-semibold text-[#FAF8F1]">
                    Move from system trends to actual research sessions.
                  </h3>
                  <p className="mt-2 text-sm leading-6 text-[#D9E2DA]">
                    Open the existing session evaluator to inspect a session, choose one of its queries, and inspect the retrieval / execution trace.
                  </p>
                </div>
                <button
                  onClick={() => navigate("/eval")}
                  className="flex shrink-0 items-center justify-center gap-2 rounded-xl px-5 py-3 text-[10px] font-bold tracking-[.13em] transition hover:-translate-y-0.5"
                  style={{ background: C.brass, color: "#fff" }}
                >
                  EVAL BY SESSION
                  <ArrowRight size={14} />
                </button>
              </div>
            </motion.section>
          </>
        )}
      </main>
    </div>
  );
}
