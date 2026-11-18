import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import { motion, AnimatePresence, useReducedMotion } from "framer-motion";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle, ArrowLeft, ArrowRight, ArrowUp, BookOpen, Check,
  ChevronDown, Clock, Copy, CornerDownRight, ExternalLink, FileText, Globe, Info,
  Leaf, LogOut, Menu, MessageCircle, Search, Scale,
  ScrollText, Settings, ShieldCheck, Sparkles, User, Volume2, VolumeX, X
} from "lucide-react";
import api from "./api/client";
import { API_BASE_URL } from "./api/config";
import { LANGUAGES, t } from "./i18n";

// Current output language for UI strings; provided by <Research>.
const LangContext = createContext("English");
function useT() {
  const lang = useContext(LangContext);
  return (key, vars) => t(key, lang, vars);
}
import ReactMarkdown from "react-markdown";

const SERIF = "font-['Newsreader']";
const MONO = "font-['IBM_Plex_Mono']";
const C = {
  ink: "#26312A",
  forest: "#2F6B3E",
  forestHi: "#25552F",
  moss: "#3F6B49",
  brass: "#BB8F42",
  brassLt: "#F4E8CB",
  parchment: "#FAF8F1",
  card: "#FFFFFF",
  line: "#EAE3CE",
  muted: "#9E9679",
  error: "#B3524F",
  warn: "#AD8134",
};

const WELCOME_MESSAGE = { id: 1, role: "assistant", type: "text", i18nKey: "chat_welcome" };

const QUICK_STARTERS = [
  { id: "qs1", icon: "🌿", label: "Is my Ayurvedic formulation patentable under Section 3(p)?", tag: "Patents" },
  { id: "qs2", icon: "📜", label: "How do I check TKDL for prior art on my formulation?", tag: "TKDL" },
  { id: "qs3", icon: "🌾", label: "What ABS approvals do I need for a herbal cosmetic using Neem?", tag: "Biodiversity" },
  { id: "qs4", icon: "🏷️", label: "Can I register a Geographical Indication for my regional product?", tag: "GI" },
  { id: "qs5", icon: "⚗️", label: "Classical vs proprietary vs phytopharmaceutical — how do I classify?", tag: "Regulatory" },
  { id: "qs6", icon: "🌍", label: "How does the WIPO GRATK Treaty 2024 affect my patent filing abroad?", tag: "International" },
];

const JURISDICTIONS = [
  { value: "national", label: "🇮🇳 National" },
  { value: "international", label: "🌍 International" },
  { value: "both", label: "⚖️ Both" },
];



const PARTNERS = [
  {
    short: "IP INDIA",
    name: "Intellectual Property India",
    href: "https://www.ipindia.gov.in/",
    src: "/logos/ipindia.png",
  },
  {
    short: "WIPO",
    name: "World Intellectual Property Organization",
    href: "https://www.wipo.int/portal/en/",
    src: "/logos/wipo.jpg",
  },
  {
    short: "AYUSH",
    name: "Ministry of AYUSH",
    href: "https://www.ayush.gov.in/",
    src: "/logos/ayush.webp",
  },
];

function SealMark({ size = 36 }) {
  return (
    <div
      className="relative flex shrink-0 items-center justify-center rounded-full text-[#FAF8F1]"
      style={{
        width: size, height: size,
        background: "radial-gradient(circle at 32% 28%, #3E7A4C, #23522E 72%)",
        boxShadow: "0 0 0 1px #BB8F4255, 0 0 0 3px #FAF8F1, 0 3px 8px rgba(38,49,42,0.14)"
      }}
    >
      <Leaf size={Math.round(size * .5)} strokeWidth={1.8} />
    </div>
  );
}

function PartnerLogo({ partner }) {
  const [failed, setFailed] = useState(false);
  return (
    <a href={partner.href} target="_blank" rel="noreferrer" className="flex items-center gap-3 rounded-xl border bg-white px-4 py-3 transition hover:-translate-y-0.5 hover:shadow-sm" style={{ borderColor: C.line }}>
      <div className="flex h-9 w-14 items-center justify-center overflow-hidden rounded-md bg-[#FAFAF7]">
        {!failed ? <img src={partner.src} alt={partner.name} className="max-h-8 max-w-full object-contain" onError={() => setFailed(true)} /> : <span className="text-[9px] font-bold tracking-[.08em]" style={{ color: C.forest }}>{partner.short}</span>}
      </div>
      <div className="min-w-0"><div className="truncate text-xs font-semibold">{partner.short}</div><div className="mt-0.5 text-[9px]" style={{ color: C.muted }}>Official site ↗</div></div>
    </a>
  );
}

function AppTopBar({ account, onMenu, jurisdiction, setJurisdiction, language, setLanguage }) {
  const navigate = useNavigate();
  const [accountOpen, setAccountOpen] = useState(false);
  const initials = (account?.name || "IP").split(" ").map(x => x[0]).join("").slice(0, 2).toUpperCase();

  const logout = () => {
    // The token is what ProtectedRoute checks — leaving it behind kept users "logged in".
    localStorage.removeItem("ipshakti_token");
    localStorage.removeItem("ipshakti_account");
    localStorage.removeItem("ipshakti_verified");
    navigate("/login");
  };

  return (
    <header className="relative z-[100] shrink-0 border-b bg-white/90 px-4 py-3 backdrop-blur-md md:px-6" style={{ borderColor: C.line }}>
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <button onClick={onMenu} className="grid h-8 w-8 place-items-center rounded-lg border md:hidden" style={{ borderColor: C.line }}><Menu size={16} /></button>
          <SealMark size={34} />
          <div className="min-w-0">
            <h1 className={`${SERIF} truncate text-sm font-semibold`}>IP-SHAKTI SAHAYAK</h1>
            <span className={`${MONO} block truncate text-[9px] tracking-wide`} style={{ color: C.muted }}>Legal research assistant · Ayurveda IP</span>
          </div>
        </div>

        <div className="hidden items-center gap-3 lg:flex">
          <SelectDropdown label="Jurisdiction" value={jurisdiction} options={JURISDICTIONS} onChange={setJurisdiction} />
          <SelectDropdown label="Output Language" value={language} options={Object.keys(LANGUAGES).map(x => ({ value: x, label: LANGUAGES[x].label }))} onChange={setLanguage} />
        </div>

        <button onClick={() => setAccountOpen(v => !v)} aria-label="Account menu" className="flex items-center gap-1.5">
          <span className="grid h-9 w-9 place-items-center rounded-full text-xs font-semibold" style={{ background: C.forest, color: C.parchment }}>{initials}</span>
          <ChevronDown size={15} style={{ color: C.muted }} />
        </button>
      </div>

      <AnimatePresence>
        {accountOpen && (
          <motion.div initial={{ opacity: 0, y: -5, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -5, scale: 0.98 }} transition={{ duration: 0.16 }} className="absolute right-4 top-[62px] z-[200] w-64 rounded-2xl border bg-white p-2 shadow-[0_18px_50px_rgba(38,49,42,.14)] md:right-6" style={{ borderColor: C.line }}>
            <div className="border-b px-3 py-2.5" style={{ borderColor: C.line }}>
              <div className="flex items-center gap-2 text-sm font-semibold"><User size={14} /> {account?.name || "Researcher"}</div>
              {account?.sub && <div className="mt-0.5 truncate text-[11px]" style={{ color: C.muted }}>{account.sub}</div>}
            </div>
            <div className="space-y-2 border-b px-3 py-3 lg:hidden" style={{ borderColor: C.line }}>
              <SelectDropdown label="Jurisdiction" value={jurisdiction} options={JURISDICTIONS} onChange={setJurisdiction} />
              <SelectDropdown label="Output Language" value={language} options={Object.keys(LANGUAGES).map(x => ({ value: x, label: LANGUAGES[x].label }))} onChange={setLanguage} />
            </div>
            <button onClick={logout} className="mt-1 flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-sm hover:bg-[#FAF8F1]"><LogOut size={14} /> Log out</button>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}

function SelectDropdown({ label, value, options, onChange }) {
  return (
    <label className="flex flex-col gap-1">
      <span className={`${MONO} text-[9px] font-semibold`} style={{ color: C.muted }}>{label}</span>
      <select value={value} onChange={e => onChange(e.target.value)} className="cursor-pointer rounded-lg border bg-white px-3 py-1.5 text-xs outline-none" style={{ borderColor: C.line }}>
        {options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}

function SideNav({ open, onClose, chats, activeChat, onNew, onSelect }) {
  const tr = useT();
  return (
    <>
      <AnimatePresence>
        {open && <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-40 bg-[#26312A]/30 md:hidden" onClick={onClose} />}
      </AnimatePresence>

      <aside className={`fixed inset-y-0 left-0 z-50 flex w-[290px] flex-col border-r bg-[#F8F6EE] transition-transform duration-300 md:static md:z-auto md:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`} style={{ borderColor: C.line }}>
        <div className="flex h-16 shrink-0 items-center justify-between border-b px-5" style={{ borderColor: C.line }}>
          <div className="flex items-center gap-2"><SealMark size={30} /><span className={`${SERIF} text-sm font-semibold`}>Research desk</span></div>
          <button onClick={onClose} className="md:hidden"><X size={17} /></button>
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          <button onClick={onNew} className="flex w-full items-center justify-center gap-2 rounded-xl py-3 text-sm font-semibold" style={{ background: C.forest, color: C.parchment }}>
            <MessageCircle size={15} /> {tr("new_research")}
          </button>

          <div className="mt-7">
            <div className={`${MONO} px-2 text-[9px] tracking-[.13em]`} style={{ color: C.muted }}>RECENT RESEARCH</div>
            <div className="mt-3 space-y-1">
              {chats.length === 0 && (
                <div className="rounded-xl border border-dashed p-4 text-xs leading-5" style={{ borderColor: C.line, color: C.muted }}>
                  Your saved questions will appear here.
                </div>
              )}
              {chats.map(chat => (
                <button key={chat.id} onClick={() => onSelect(chat.id)} className={`group flex w-full items-start gap-3 rounded-xl px-3 py-3 text-left transition ${activeChat === chat.id ? "bg-white shadow-sm" : "hover:bg-white/70"}`}>
                  <div className="mt-0.5 grid h-7 w-7 place-items-center rounded-lg" style={{ background: C.brassLt, color: C.brass }}><FileText size={13} /></div>
                  <div className="min-w-0"><div className="truncate text-xs font-medium">{chat.title}</div><div className="mt-1 text-[10px]" style={{ color: C.muted }}>{chat.count} result{chat.count === 1 ? "" : "s"}</div></div>
                </button>
              ))}
            </div>
          </div>

          <div className="mt-8">
            <div className={`${MONO} px-2 text-[9px] tracking-[.13em]`} style={{ color: C.muted }}>RESOURCES</div>
            <div className="mt-2 space-y-1">
              <WorkspaceLink icon={<BookOpen size={14} />} label="Help & documentation" onClick={() => window.location.href = "/help"} />
            </div>
          </div>
        </div>

        <div className="border-t p-4" style={{ borderColor: C.line }}>
          <div className="rounded-xl border bg-white p-3" style={{ borderColor: C.line }}>
            <div className="flex items-center gap-2 text-[10px] font-semibold"><ShieldCheck size={13} style={{ color: C.forest }} /> Evidence-first workspace</div>
            <p className="mt-2 text-[10px] leading-4" style={{ color: C.muted }}>Use the source panel to verify the underlying document before relying on a result.</p>
          </div>
        </div>
      </aside>
    </>
  );
}

function WorkspaceLink({ icon, label, onClick }) {
  return <button onClick={onClick} className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-xs font-medium hover:bg-white">{icon}{label}</button>;
}

function EmptyState({ onSend, input, setInput, typing, status, jurisdiction, setJurisdiction }) {
  const tr = useT();
  const submit = () => onSend(input);

  return (
    <div className="flex flex-col">
      {/* Branding / partner section stays above the chat-first area */}
      <div className="border-b px-3 py-9 md:px-8" style={{ borderColor: C.line }}>
        <div className="mx-auto grid w-full max-w-5xl gap-7 md:grid-cols-[1fr_2fr] md:items-center">
          <div>
            <div
              className="inline-flex items-center gap-2 rounded-full border px-3 py-1.5"
              style={{ borderColor: "#2F6B3E25", background: "#2F6B3E08", color: C.forest }}
            >
              <Sparkles size={12} />
              <span className={`${MONO} text-[9px] font-semibold tracking-wide`}>AI legal research assistant · AYUSH IP</span>
            </div>
            <h2 className={`${SERIF} mt-6 text-6xl leading-[.88] tracking-[-.045em] md:text-7xl`}>IP-SHAKTI<br /><i style={{ color: C.forest }}>Sahayak.</i></h2>
            <p className="mt-5 max-w-2xl text-base leading-7" style={{ color: "#6E6852" }}>
              Ayurveda intellectual property and regulatory research — every answer traced to a statute, treaty article or registry record.
            </p>
          </div>

          <div>
            <div className="grid gap-3 sm:grid-cols-3">
              {PARTNERS.map(p => <PartnerLogo key={p.short} partner={p} />)}
            </div>
            <div className="mt-5 grid gap-3 sm:grid-cols-3">
              <TrustPill icon={<ShieldCheck size={14} />} text="Evidence-first" />
              <TrustPill icon={<Clock size={14} />} text="Search in context" />
              <TrustPill icon={<Scale size={14} />} text="Not legal advice" />
            </div>
          </div>
        </div>
      </div>

      {/* Chat-first section below the branding block */}
      <div className="flex flex-col items-center px-3 py-12 md:px-8 md:py-14">
        <div className="mx-auto flex w-full max-w-5xl flex-col items-center text-center">
          <div className="w-full max-w-3xl">
            <div
              className="flex items-end gap-2 rounded-2xl border bg-white p-2 shadow-[0_8px_30px_rgba(38,49,42,.06)] focus-within:shadow-[0_0_0_3px_rgba(47,107,62,.08)]"
              style={{ borderColor: C.line }}
            >
              <textarea
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={e => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    submit();
                  }
                }}
                rows={1}
                placeholder={tr("chat_placeholder")}
                className="min-h-11 flex-1 resize-none bg-transparent px-3 py-2.5 text-sm outline-none"
              />
              <button
                disabled={!input.trim() || typing}
                onClick={submit}
                className="grid h-10 w-10 shrink-0 place-items-center rounded-xl disabled:opacity-35"
                style={{ background: C.forest, color: C.parchment }}
              >
                <ArrowUp size={17} strokeWidth={2.5} />
              </button>
            </div>
            <div className="mt-2 flex items-center justify-between px-1 text-[9px]" style={{ color: C.muted }}>
              <span className="flex items-center gap-3"><ModeSelect jurisdiction={jurisdiction} setJurisdiction={setJurisdiction} /><span>{tr(status)}</span></span>
              <span>{tr("not_legal_advice")}</span>
            </div>
          </div>

          <h2 className={`${SERIF} mt-9 text-2xl tracking-[-.02em] md:text-3xl`}>
            {tr("empty_heading")}
          </h2>
          <p className="mt-2 max-w-xl text-sm leading-6" style={{ color: C.muted }}>
            Start with a focused research question or choose a suggested starting point below.
          </p>

          <div className="mt-7 w-full max-w-5xl">
            <div className={`${MONO} mb-3 px-1 text-[9px] font-semibold tracking-[.15em]`} style={{ color: C.muted }}>
              SUGGESTED STARTING POINTS
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {QUICK_STARTERS.map((q, i) => (
                <motion.button
                  key={q.label}
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: .07 * i }}
                  whileHover={{ y: -2 }}
                  whileTap={{ scale: .98 }}
                  onClick={() => onSend(q.label, q.id)}
                  className="group flex min-h-[125px] flex-col items-start rounded-2xl border bg-white p-5 text-left transition"
                  style={{ borderColor: C.line }}
                >
                  <div className="flex w-full items-center justify-between">
                    <span className="text-xl">{q.icon}</span>
                    <span
                      className={`${MONO} rounded-full px-2 py-1 text-[8px] font-semibold`}
                      style={{ background: C.brassLt, color: C.brass }}
                    >
                      {q.tag}
                    </span>
                  </div>
                  <span className="mt-4 text-sm font-medium leading-snug">{q.label}</span>
                  <span className="mt-auto inline-flex items-center gap-1 pt-3 text-[10px] font-semibold" style={{ color: C.muted }}>
                    Ask this <ArrowRight size={11} />
                  </span>
                </motion.button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function TrustPill({ icon, text }) {
  return <div className="flex items-center gap-2 text-xs" style={{ color: "#6E6852" }}>{icon}{text}</div>;
}

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }
  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-red-900">
          <h2 className="font-bold">Render Error</h2>
          <pre className="mt-2 text-xs overflow-auto">{this.state.error.message}</pre>
        </div>
      );
    }
    return this.props.children;
  }
}

function MessageBubble({ msg, onViewReferences, onListen, playingText, onFollowUp }) {
  const tr = useT();
  const isUser = msg.role === "user";
  const text = msg.i18nKey ? tr(msg.i18nKey) : msg.text;
  if (msg.type === "research") {
    return (
      <ResearchCard data={msg.researchData} onViewReferences={onViewReferences} onListen={onListen} playingText={playingText} onFollowUp={onFollowUp} />
    );
  }

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className={`mx-auto flex w-full max-w-4xl items-start gap-4 rounded-2xl p-4 md:p-6 ${isUser ? "" : "border bg-white shadow-[0_2px_10px_rgba(38,49,42,.045)]"}`} style={{ borderColor: C.line }}>
      <div className="shrink-0">
        {isUser ? <div className="grid h-8 w-8 place-items-center rounded-full border" style={{ background: C.brassLt, borderColor: "#E6D8AE", color: "#8C6A2A" }}><User size={15} /></div> : <SealMark size={32} />}
      </div>
      <div className="min-w-0 flex-1">
        <div className={`${MONO} mb-1 text-[9px] font-semibold tracking-wide`} style={{ color: C.muted }}>{isUser ? "YOU" : "IP-SHAKTI SAHAYAK"}</div>
        <div className="whitespace-pre-wrap text-sm leading-7" style={{ color: "#495245" }}>{text}</div>
        {!isUser && text && <button onClick={() => onListen?.(text)} className="mt-3 inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[10px]" style={{ borderColor: C.line, color: C.muted }}>
          {playingText === text ? <VolumeX size={12} /> : <Volume2 size={12} />}
          {playingText === text ? tr("stop") : tr("listen")}
        </button>}
      </div>
    </motion.div>
  );
}

function ResearchCard({ data, onViewReferences, onListen, playingText, onFollowUp }) {
  const tr = useT();
  const [showTrace, setShowTrace] = useState(false);

  if (!data) return null;

  if (data.abstained) {
    return (
      <div className="mx-auto w-full max-w-4xl rounded-2xl border bg-white p-6 shadow-sm" style={{ borderColor: C.line }}>
        <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold" style={{ color: C.warn }}><AlertTriangle size={15} /> No answer for this question</h3>
        <p className="text-sm leading-6 text-gray-700">{data.abstain_reason || "The assistant abstained from answering this query."}</p>

        {data.execution_trace && data.execution_trace.length > 0 && (
          <div className="mt-4 border-t pt-4" style={{ borderColor: C.line }}>
            <button
              onClick={() => setShowTrace(!showTrace)}
              className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium hover:bg-gray-50"
              style={{ borderColor: C.line }}
            >
              <Settings size={14} style={{ color: C.muted }} />
              {showTrace ? "Hide Trace Debug" : "Show Trace Debug"}
            </button>
            {showTrace && (
              <pre className="mt-4 max-h-[300px] overflow-auto whitespace-pre-wrap rounded-xl bg-gray-50 border p-4 text-[10px]" style={{ borderColor: C.line }}>
                {data.execution_trace.join("\n")}
              </pre>
            )}
          </div>
        )}
      </div>
    );
  }

  const hasNational = !!data.national_answer?.answer;
  const hasInternational = !!data.international_answer?.answer;
  const totalCitations = (data.national_citations?.length || 0) + (data.international_citations?.length || 0);

  return (
    <div className="mx-auto w-full max-w-4xl rounded-2xl border bg-white p-6 shadow-sm" style={{ borderColor: C.line }}>
      <div className="flex flex-col gap-6">
        {hasNational && (
          <AnswerSection
            title={tr("answer_national")}
            answer={data.national_answer}
            citations={data.national_citations}
            liveEvidence={data.live_evidence}
            onListen={onListen}
            separated={false}
            playingText={playingText}
            onOpenCitation={(c) => onViewReferences(data, c)}
            onFollowUp={onFollowUp}
          />
        )}

        {hasInternational && (
          <AnswerSection
            title={tr("answer_international")}
            answer={data.international_answer}
            citations={data.international_citations}
            liveEvidence={data.live_evidence}
            onListen={onListen}
            separated={hasNational}
            playingText={playingText}
            onOpenCitation={(c) => onViewReferences(data, c)}
            onFollowUp={onFollowUp}
          />
        )}

        {!hasNational && !hasInternational && (
          <p className="text-sm text-gray-500 italic">No answer was generated.</p>
        )}
      </div>

      <WebSources items={data.live_evidence} />

      <div className="mt-6 flex flex-wrap items-center gap-3 border-t pt-4" style={{ borderColor: C.line }}>
        {totalCitations > 0 && (
          <button
            onClick={() => onViewReferences(data)}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium hover:bg-gray-50"
            style={{ borderColor: C.line }}
          >
            <BookOpen size={14} style={{ color: C.forest }} />
            {tr("view_references", { n: totalCitations })}
          </button>
        )}

        {data.execution_trace && data.execution_trace.length > 0 && (
          <button
            onClick={() => setShowTrace(!showTrace)}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium hover:bg-gray-50"
            style={{ borderColor: C.line }}
          >
            <Settings size={14} style={{ color: C.muted }} />
            {showTrace ? "Hide Trace Debug" : "Show Trace Debug"}
          </button>
        )}
      </div>

      {showTrace && data.execution_trace && data.execution_trace.length > 0 && (
        <div className="mt-4 rounded-xl bg-gray-50 p-4 border" style={{ borderColor: C.line }}>
          <h4 className={`${MONO} text-[9px] font-semibold tracking-wide mb-2`} style={{ color: C.muted }}>EXECUTION TRACE</h4>
          <pre className="max-h-[300px] overflow-auto whitespace-pre-wrap text-[10px] text-gray-700">
            {data.execution_trace.join("\n")}
          </pre>
        </div>
      )}
    </div>
  );
}

const EVIDENCE_BADGES = {
  VERIFIED: { label: "badge_verified", color: C.forest, bg: "#2F6B3E12", icon: ShieldCheck },
  PARTIAL: { label: "badge_partial", color: C.warn, bg: "#AD813414", icon: AlertTriangle },
  NONE: { label: "badge_none", color: C.error, bg: "#B3524F12", icon: AlertTriangle },
};

function EvidenceBadge({ status }) {
  const tr = useT();
  const badge = EVIDENCE_BADGES[status];
  if (!badge) return null;
  const Icon = badge.icon;
  return (
    <span className={`${MONO} inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[9px] font-semibold`} style={{ color: badge.color, background: badge.bg }}>
      <Icon size={11} /> {tr(badge.label)}
    </span>
  );
}

// react-markdown passes its AST node to custom renderers; keep it off the DOM.
function withoutNode(props) {
  const rest = { ...props };
  delete rest.node;
  return rest;
}

// [E3] → corpus citation chip, [W1] → web source chip. Rendered through a
// "#cite-" link so react-markdown keeps them inline with the sentence.
function linkCitations(text) {
  return text.replace(/\[(E|W)(\d+)\]/g, "[$1$2](#cite-$1$2)");
}

function CitationChip({ tag, citation, web, onOpen }) {
  const isWeb = tag.startsWith("W");
  const title = isWeb
    ? (web?.title || "Web source")
    : citation ? `${citation.act_name} · ${citation.section_or_article} · p. ${citation.page_start}` : tag;
  const style = isWeb
    ? { background: "#F3EFE4", color: "#7A6A45", borderColor: "#E2D8BE" }
    : { background: C.brassLt, color: "#7A5A1E", borderColor: "#E6D8AE" };
  const cls = `${MONO} mx-0.5 inline-flex -translate-y-px items-center rounded border px-1 text-[9px] font-semibold no-underline align-middle transition hover:brightness-95`;
  if (isWeb) {
    return <a href={web?.url || "#"} target="_blank" rel="noreferrer" title={title} className={cls} style={style}>{tag}</a>;
  }
  return <button type="button" title={title} onClick={() => citation && onOpen(citation)} className={cls} style={style}>{tag}</button>;
}

function AnswerSection({ title, answer, citations = [], liveEvidence = [], separated, onListen, playingText, onOpenCitation, onFollowUp }) {
  const tr = useT();
  const [copied, setCopied] = useState(false);
  if (!answer || !answer.answer) return null;

  const content = typeof answer.answer === "string"
    ? answer.answer
    : JSON.stringify(answer.answer, null, 2);

  const playing = playingText === content;
  const byIndex = Object.fromEntries(citations.map(c => [`E${c.index}`, c]));
  const spoken = content.replace(/\[(E|W)\d+\]/g, "");

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch { /* clipboard unavailable */ }
  };

  return (
    <section
      className={separated ? "mt-6 border-t pt-6" : ""}
      style={{ borderColor: C.line }}
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-semibold">{title}</h3>
          <EvidenceBadge status={answer.evidence_status} />
        </div>

        <div className="flex items-center gap-1.5">
          <button onClick={copy} className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10px]" style={{ borderColor: C.line, color: C.muted }}>
            {copied ? <Check size={12} /> : <Copy size={12} />}
            {copied ? tr("copied") : tr("copy")}
          </button>
          <button
            onClick={() => onListen?.(spoken)}
            className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10px]"
            style={{ borderColor: C.line, color: C.muted }}
          >
            {playingText === spoken || playing ? <VolumeX size={12} /> : <Volume2 size={12} />}
            {playingText === spoken || playing ? tr("stop") : tr("listen")}
          </button>
        </div>
      </div>

      <div className="text-sm leading-7" style={{ color: "#495245" }}>
        <ReactMarkdown
          components={{
            p: (props) => <p className="mb-3" {...withoutNode(props)} />,
            h1: (props) => <h4 className={`${SERIF} mt-5 mb-2 text-lg text-black`} {...withoutNode(props)} />,
            h2: (props) => <h4 className={`${SERIF} mt-5 mb-2 text-lg text-black`} {...withoutNode(props)} />,
            h3: (props) => <h4 className="mt-4 mb-2 text-sm font-semibold text-black" {...withoutNode(props)} />,
            h4: (props) => <h4 className="mt-4 mb-2 text-sm font-semibold text-black" {...withoutNode(props)} />,
            ul: (props) => <ul className="mb-3 list-disc space-y-1 pl-5" {...withoutNode(props)} />,
            ol: (props) => <ol className="mb-3 list-decimal space-y-1 pl-5" {...withoutNode(props)} />,
            li: (props) => <li className="pl-0.5" {...withoutNode(props)} />,
            strong: (props) => <strong className="font-semibold text-black" {...withoutNode(props)} />,
            blockquote: (props) => <blockquote className="my-3 border-l-2 pl-4 italic" style={{ borderColor: C.brass, color: "#5B5545" }} {...withoutNode(props)} />,
            a: ({ href = "", children }) => {
              if (href.startsWith("#cite-")) {
                const tag = href.slice(6);
                return <CitationChip tag={tag} citation={byIndex[tag]} web={liveEvidence[Number(tag.slice(1)) - 1]} onOpen={onOpenCitation} />;
              }
              return <a href={href} target="_blank" rel="noreferrer" className="font-medium underline underline-offset-2" style={{ color: C.forest }}>{children}</a>;
            },
          }}
        >
          {linkCitations(content)}
        </ReactMarkdown>
      </div>

      {answer.follow_up_questions?.length > 0 && (
        <div className="mt-4">
          <div className={`${MONO} mb-2 text-[9px] font-semibold tracking-[.12em]`} style={{ color: C.muted }}>{tr("ask_next")}</div>
          <div className="flex flex-wrap gap-2">
            {answer.follow_up_questions.map(q => (
              <button key={q} onClick={() => onFollowUp?.(q)} className="inline-flex items-center gap-1.5 rounded-full border bg-white px-3 py-1.5 text-left text-xs transition hover:-translate-y-0.5" style={{ borderColor: C.line, color: "#495245" }}>
                <CornerDownRight size={12} style={{ color: C.brass }} /> {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {answer.standing_disclaimer && (
        <div
          className="mt-5 border-t pt-4 text-xs leading-5"
          style={{
            borderColor: C.line,
            color: C.muted
          }}
        >
          {String(answer.standing_disclaimer)}
        </div>
      )}
    </section>
  );
}

function WebSources({ items }) {
  const tr = useT();
  if (!items?.length) return null;
  return (
    <div className="mt-5 rounded-xl border p-4" style={{ borderColor: "#E2D8BE", background: "#FBF8EF" }}>
      <div className="flex items-center gap-2 text-xs font-semibold" style={{ color: "#7A6A45" }}>
        <Globe size={13} /> {tr("web_sources")}
      </div>
      <ol className="mt-2 space-y-1.5">
        {items.map((w, i) => (
          <li key={`${w.url}-${i}`} className="flex gap-2 text-xs">
            <span className={`${MONO} text-[9px] font-semibold`} style={{ color: C.muted }}>W{i + 1}</span>
            <a href={w.url} target="_blank" rel="noreferrer" className="truncate underline-offset-2 hover:underline" style={{ color: C.forest }}>{w.title || w.url}</a>
          </li>
        ))}
      </ol>
    </div>
  );
}

const RESEARCH_STAGES = ["stage_1", "stage_2", "stage_3", "stage_4", "stage_5"];

function TypingState() {
  const tr = useT();
  const [stage, setStage] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setStage(s => Math.min(s + 1, RESEARCH_STAGES.length - 1)), 3500);
    return () => clearInterval(id);
  }, []);
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mx-auto flex w-full max-w-4xl items-center gap-4 rounded-2xl border bg-white p-5" style={{ borderColor: C.line }}>
      <SealMark size={32} />
      <div className="min-w-0 flex-1">
        <div className={`${MONO} text-[9px] font-semibold`} style={{ color: C.muted }}>IP-SHAKTI SAHAYAK</div>
        <div className="mt-1 flex items-center gap-2 text-sm italic" style={{ color: "#6E6852" }}>
          <span className="h-1.5 w-1.5 animate-pulse rounded-full" style={{ background: C.brass }} /> {tr(RESEARCH_STAGES[stage])}
        </div>
        <div className="mt-3 flex gap-1">
          {RESEARCH_STAGES.map((_, i) => <span key={i} className="h-1 flex-1 rounded-full transition-colors duration-500" style={{ background: i <= stage ? C.forest : C.line }} />)}
        </div>
      </div>
    </motion.div>
  );
}

function ModeSelect({ jurisdiction, setJurisdiction }) {
  return (
    <label className="inline-flex items-center gap-1.5">
      <Scale size={11} />
      <select value={jurisdiction} onChange={e => setJurisdiction(e.target.value)} className="cursor-pointer bg-transparent text-[10px] font-semibold outline-none" style={{ color: C.forest }} aria-label="Jurisdiction">
        {JURISDICTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}

function ClarificationQuestion({ question, onAnswer }) {
  const tr = useT();
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mx-auto flex w-full max-w-4xl items-start gap-4">
      <SealMark size={32} />
      <div className="relative w-full overflow-hidden rounded-2xl border bg-white p-6" style={{ borderColor: C.line }}>
        <span className="absolute inset-y-0 left-0 w-1.5" style={{ background: C.brass }} />
        <div className={`${MONO} text-[9px] tracking-wide`} style={{ color: C.brass }}>{tr("clarification_needed")}</div>
        <h2 className={`${SERIF} mt-2 text-xl`}>{question}</h2>
        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          {["yes", "no"].map(v => <button key={v} onClick={() => onAnswer(v)} className="flex items-center justify-between rounded-xl border p-4 text-left transition hover:-translate-y-0.5" style={{ borderColor: C.line }}><div><strong className="block text-sm">{tr(v)}</strong><span className="text-xs" style={{ color: C.muted }}>{tr(v + "_hint")}</span></div><ArrowRight size={14} style={{ color: C.muted }} /></button>)}
        </div>
      </div>
    </motion.div>
  );
}

function ReferenceSidebar({ data, focus, onClose }) {
  const [activePdf, setActivePdf] = useState(focus || null);
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);

  // Sources the answer actually cited come first; the rest were retrieved but unused.
  const all = [
    ...(data?.national_citations || []).map(x => ({ ...x, group: "Indian" })),
    ...(data?.international_citations || []).map(x => ({ ...x, group: "International" })),
  ].sort((a, b) => Number(Boolean(b.cited)) - Number(Boolean(a.cited)));
  const filtered = all.filter(ref => `${ref.act_name || ""} ${ref.section_or_article || ""}`.toLowerCase().includes(query.toLowerCase()));
  const pageSize = 4;
  const paginated = filtered.slice((page - 1) * pageSize, page * pageSize);
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));

  return (
    <>
      <div className="fixed inset-0 z-40 bg-[#26312A]/25 backdrop-blur-[2px]" onClick={onClose} />
      <aside className="fixed inset-y-0 right-0 z-50 flex w-full flex-col border-l bg-[#FAF8F1] shadow-2xl sm:w-[460px]" style={{ borderColor: C.line }}>
        <div className="flex items-center justify-between border-b bg-white p-5" style={{ borderColor: C.line }}>
          <div><h2 className={`${SERIF} text-xl`}>References & Sources</h2><p className="mt-1 text-[10px]" style={{ color: C.muted }}>Verify against the underlying document.</p></div>
          <button onClick={onClose} className="rounded-full p-2 hover:bg-[#F4E8CB]/40"><X size={17} /></button>
        </div>

        <div className="border-b bg-white p-4" style={{ borderColor: C.line }}>
          <div className="relative"><Search className="absolute left-3 top-1/2 -translate-y-1/2" size={14} style={{ color: C.muted }} /><input value={query} onChange={e => { setQuery(e.target.value); setPage(1) }} placeholder="Filter references…" className="w-full rounded-xl border bg-transparent py-2.5 pl-9 pr-3 text-xs outline-none" style={{ borderColor: C.line }} /></div>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {paginated.length === 0 && <div className="py-12 text-center text-sm italic" style={{ color: C.muted }}>No matching verified sources.</div>}
          {paginated.map((ref, i) => (
            <div key={`${ref.index}-${i}`} className="relative mb-3 rounded-xl border bg-white p-4 pl-5" style={{ borderColor: C.line }}>
              <span className="absolute inset-y-0 left-0 w-1.5 rounded-l-xl" style={{ background: C.brass }} />
              <div className="flex items-start gap-3">
                <div className="grid h-8 w-8 shrink-0 place-items-center rounded-full" style={{ background: C.brassLt, color: "#8C6A2A" }}><ScrollText size={14} /></div>
                <div className="min-w-0 flex-1">
                  <div className={`${MONO} flex items-center gap-2 text-[9px]`} style={{ color: C.brass }}>
                    <span>E{ref.index || i + 1} · {ref.group}</span>
                    {ref.cited ? <span className="rounded px-1 font-semibold" style={{ background: "#2F6B3E14", color: C.forest }}>CITED</span> : <span style={{ color: C.muted }}>retrieved</span>}
                  </div>
                  <div className={`${SERIF} mt-1 text-[15px] font-medium`}>{ref.act_name || ref.title || "Source record"}</div>
                  {ref.section_or_article && <div className="mt-0.5 text-xs font-medium" style={{ color: "#6E6852" }}>{ref.section_or_article}{ref.page_start ? ` · p. ${ref.page_start}` : ""}</div>}
                  {ref.snippet && <p className="mt-2 line-clamp-3 text-[11px] leading-5" style={{ color: C.muted }}>“{ref.snippet}…”</p>}
                  {ref.document_id ? <button onClick={() => setActivePdf(ref)} className="mt-2 inline-flex items-center gap-1 text-xs font-semibold" style={{ color: C.forest }}>Verify original document <ArrowRight size={12} /></button> : (
                    <a href={ref.url || "#"} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 text-xs font-semibold" style={{ color: C.forest }}>Open source <ExternalLink size={12} /></a>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>

        <div className="flex items-center justify-between border-t bg-white p-4" style={{ borderColor: C.line }}>
          <button disabled={page <= 1} onClick={() => setPage(v => v - 1)} className="rounded-lg border px-3 py-2 text-xs disabled:opacity-35" style={{ borderColor: C.line }}>Previous</button>
          <span className={`${MONO} text-[9px]`} style={{ color: C.muted }}>Page {page} / {pages}</span>
          <button disabled={page >= pages} onClick={() => setPage(v => v + 1)} className="rounded-lg border px-3 py-2 text-xs disabled:opacity-35" style={{ borderColor: C.line }}>Next</button>
        </div>

        <AnimatePresence>
          {activePdf && (
            <motion.div initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }} className="absolute inset-0 z-10 flex flex-col bg-[#FAF8F1]">
              <div className="flex items-center justify-between border-b bg-white p-4" style={{ borderColor: C.line }}>
                <button onClick={() => setActivePdf(null)} className="inline-flex items-center gap-1.5 text-xs font-medium" style={{ color: C.muted }}><ArrowLeft size={14} /> All sources</button>
                <div className="min-w-0 px-3 text-center">
                  <div className="truncate text-xs font-semibold">{activePdf.act_name}</div>
                  <div className="truncate text-[10px]" style={{ color: C.muted }}>{activePdf.section_or_article} · p. {activePdf.page_start || 1}</div>
                </div>
                <div className="flex items-center gap-2">
                  {activePdf.document_id && <a href={`${API_BASE_URL}/pdf/${encodeURIComponent(activePdf.document_id)}#page=${activePdf.page_start || 1}`} target="_blank" rel="noreferrer" title="Open in new tab"><ExternalLink size={15} /></a>}
                  <button onClick={onClose}><X size={17} /></button>
                </div>
              </div>
              <div className="flex-1 p-4">
                {activePdf.document_id ? (
                  <iframe src={`${API_BASE_URL}/pdf/${encodeURIComponent(activePdf.document_id)}#page=${activePdf.page_start || 1}`} title="PDF verification" className="h-full w-full rounded-xl border bg-white" style={{ borderColor: C.line }} />
                ) : (
                  <div className="grid h-full place-items-center rounded-xl border bg-white p-6 text-center" style={{ borderColor: C.line }}>
                    <div><FileText className="mx-auto" size={28} style={{ color: C.muted }} /><p className="mt-3 text-sm">Wire your PDF route here.</p></div>
                  </div>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </aside>
    </>
  );
}

function Research() {
  const reduceMotion = useReducedMotion();
  const [account] = useState(() => {
    try { return JSON.parse(localStorage.getItem("ipshakti_account") || "null"); } catch { return null; }
  });
  const [menuOpen, setMenuOpen] = useState(false);
  const [messages, setMessages] = useState([
    WELCOME_MESSAGE
  ]);
  const [input, setInput] = useState("");
  const [typing, setTyping] = useState(false);
  const [pending, setPending] = useState(null);
  const [playingText, setPlayingText] = useState(null);
  const [referenceData, setReferenceData] = useState(null);
  const [referenceFocus, setReferenceFocus] = useState(null);
  const [jurisdiction, setJurisdictionState] = useState(() => localStorage.getItem("ipshakti_jurisdiction") || "national");
  const [language, setLanguageState] = useState(() => localStorage.getItem("ipshakti_language") || account?.language || "English");
  const setJurisdiction = (v) => { localStorage.setItem("ipshakti_jurisdiction", v); setJurisdictionState(v); };
  const setLanguage = (v) => { localStorage.setItem("ipshakti_language", v); setLanguageState(v); };
  const tr = (key, vars) => t(key, language, vars);
  const openReferences = (data, focus = null) => { setReferenceFocus(focus); setReferenceData(data); };
  const [chats, setChats] = useState(() => {
    try { return JSON.parse(localStorage.getItem("ipshakti_chats") || "[]"); } catch { return []; }
  });
  const [status, setStatus] = useState("status_ready");
  const [sessionId, setSessionId] = useState(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
  }, [messages, typing, pending, reduceMotion]);

  useEffect(() => {
    localStorage.setItem("ipshakti_chats", JSON.stringify(chats));
  }, [chats]);

  useEffect(() => {
    if (sessionId && messages.length > 0) {
      localStorage.setItem(`ipshakti_msgs_${sessionId}`, JSON.stringify(messages));
    }
  }, [sessionId, messages]);

  const loadChat = (chatId) => {
    if (typing || pending) return;
    const saved = localStorage.getItem(`ipshakti_msgs_${chatId}`);
    if (saved) {
      try {
        let loaded = JSON.parse(saved);
        if (loaded.length > 0 && !(loaded[0]?.type === "text" && (loaded[0].i18nKey === "chat_welcome" || loaded[0].text?.includes("Welcome to IP-SHAKTI Sahayak")))) {
          loaded = [WELCOME_MESSAGE, ...loaded];
        }
        setMessages(loaded);
        setSessionId(chatId);
        setPending(null);
        setReferenceData(null);
      } catch (error) {
        console.error("Failed to load chat history", error);
      }
    }
    setMenuOpen(false);
  };

  const send = async (text, starterId = null) => {
    const q = text.trim();
    if (!q || typing) return;
    setMessages(prev => [...prev, { id: Date.now(), role: "user", type: "text", text: q }]);
    setInput("");
    setTyping(true);
    setStatus("status_researching");

    try {
      let currentSessionId = sessionId;
      const jurisdictionMode = jurisdiction;

      if (!currentSessionId) {
        currentSessionId = await api.createSession(jurisdictionMode, language);
        setSessionId(currentSessionId);
      }

      const rawResponse = await api.sendChatMessage(currentSessionId, q, jurisdictionMode, language, starterId);
      const response = rawResponse?.data ?? rawResponse;

      console.log("BACKEND RESPONSE:", response);

      if (!response || typeof response !== "object") {
        throw new Error("Invalid response received from backend");
      }

      if (response.type === "clarification") {
        setPending(response.question);
        setTyping(false);
        setStatus("status_waiting");
        return;
      }

      if (response.type === "greeting" && typeof response.message === "string") {
        setMessages(prev => [...prev, {
          id: Date.now() + 1,
          role: "assistant",
          type: "text",
          text: response.message
        }]);
        return;
      }

      const normalizeAnswer = (answer) => {
        if (!answer) return null;
        if (typeof answer === "string") {
          return { answer, standing_disclaimer: null };
        }
        if (typeof answer === "object") {
          let text = answer.answer;
          if (typeof text === "object" && text !== null) {
            text = JSON.stringify(text, null, 2);
          }
          return {
            answer: typeof text === "string" ? text : String(text ?? ""),
            standing_disclaimer: answer.standing_disclaimer ? String(answer.standing_disclaimer) : null,
            evidence_status: answer.evidence_status || null,
            follow_up_questions: Array.isArray(answer.follow_up_questions) ? answer.follow_up_questions.map(String) : [],
          };
        }
        return { answer: String(answer), standing_disclaimer: null };
      };

      const replyMsg = {
        id: Date.now() + 1,
        type: "research",
        role: "assistant",
        researchData: {
          jurisdiction_mode: response.jurisdiction_mode || jurisdictionMode,
          formulation_category: response.formulation_category || "ayurveda",
          overall_status: response.overall_status || "UNKNOWN",
          abstained: Boolean(response.abstained),
          abstain_reason: response.abstain_reason || null,
          national_answer: normalizeAnswer(response.national_answer),
          international_answer: normalizeAnswer(response.international_answer),
          national_citations: Array.isArray(response.national_citations) ? response.national_citations : [],
          international_citations: Array.isArray(response.international_citations) ? response.international_citations : [],
          execution_trace: Array.isArray(response.execution_trace) ? response.execution_trace : [],
          live_evidence: Array.isArray(response.live_evidence) ? response.live_evidence : [],
        }
      };

      setMessages(prev => [...prev, replyMsg]);
      setChats(prev => {
        const existing = prev.findIndex(c => c.id === currentSessionId);
        if (existing !== -1) {
          const updated = [...prev];
          updated[existing] = { ...updated[existing], count: updated[existing].count + 1 };
          return updated;
        }
        return [{ id: currentSessionId, title: q.length > 34 ? q.slice(0, 34) + "…" : q, count: 1 }, ...prev].slice(0, 10);
      });
    } catch (error) {
      console.error(error);
      const msg = /rate limit|429/i.test(error.message || "")
        ? "You're sending questions faster than the server allows. Please wait a minute and try again."
        : /failed to fetch|networkerror/i.test(error.message || "")
          ? "I couldn't reach the IP-SHAKTI server. Check that the backend is running and try again."
          : "Something went wrong while researching this question: " + error.message;
      setMessages(prev => [...prev, { id: Date.now() + 1, role: "assistant", type: "text", text: msg }]);
    } finally {
      setTyping(false);
      setStatus("status_ready");
    }
  };

  const onClarification = (answer) => {
    setPending(null);
    send(answer);
  };

  const getVoicesAsync = () => new Promise(resolve => {
    const voices = window.speechSynthesis.getVoices();
    if (voices.length) return resolve(voices);
    window.speechSynthesis.onvoiceschanged = () => resolve(window.speechSynthesis.getVoices());
  });

  const listenText = async (text) => {
    if (!("speechSynthesis" in window)) return;

    window.speechSynthesis.cancel();

    if (playingText === text) {
      setPlayingText(null);
      return;
    }

    setPlayingText(text);

    const langCode = LANGUAGES[language]?.code || "en-IN";

    const voices = await getVoicesAsync();
    const match = voices.find(v => v.lang === langCode) || voices.find(v => v.lang.startsWith(langCode.split("-")[0]));

    const u = new SpeechSynthesisUtterance(text);
    u.lang = langCode;
    if (match) u.voice = match;
    u.rate = .9;

    u.onend = () => setPlayingText(curr => curr === text ? null : curr);
    u.onerror = () => setPlayingText(curr => curr === text ? null : curr);

    window.speechSynthesis.speak(u);
  };

  const newResearch = () => {
    setMessages([WELCOME_MESSAGE]);
    setSessionId(null);
    setPending(null);
    setInput("");
    setReferenceData(null);
    setReferenceFocus(null);
    setTyping(false);
    setStatus("status_ready");
    setMenuOpen(false);
  };

  const isEmptyState = messages.length === 1 && !typing && !pending;

  return (
    <LangContext.Provider value={language}>
    <ErrorBoundary>
      <div className="flex h-[100dvh] overflow-hidden bg-[#FAF8F1] font-['IBM_Plex_Sans'] antialiased" style={{ color: C.ink }}>
        <SideNav open={menuOpen} onClose={() => setMenuOpen(false)} chats={chats} activeChat={sessionId} onNew={newResearch} onSelect={loadChat} />

        <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
          <AppTopBar account={account} onMenu={() => setMenuOpen(true)} jurisdiction={jurisdiction} setJurisdiction={setJurisdiction} language={language} setLanguage={setLanguage} />

          <section className="min-h-0 flex-1 overflow-hidden">
            <div className="flex h-full flex-col">
              <div className="flex-1 overflow-y-auto px-3 py-5 md:px-8 md:py-7">
                {isEmptyState ? (
                  <EmptyState onSend={send} input={input} setInput={setInput} typing={typing} status={status} jurisdiction={jurisdiction} setJurisdiction={setJurisdiction} />
                ) : (
                  <div className="space-y-4">
                    <AnimatePresence initial={false}>
                      {messages.map(msg => (
                        <ErrorBoundary key={msg.id}>
                          <MessageBubble msg={msg} onViewReferences={openReferences} onListen={listenText} playingText={playingText} onFollowUp={(q) => send(q)} />
                        </ErrorBoundary>
                      ))}
                    </AnimatePresence>

                    {pending && <ClarificationQuestion question={pending} onAnswer={onClarification} />}
                    {typing && <TypingState />}
                    <div ref={bottomRef} />
                  </div>
                )}
              </div>

              {!isEmptyState && !pending && (
                <div className="shrink-0 border-t bg-white/70 px-3 py-4 backdrop-blur-md md:px-8" style={{ borderColor: C.line }}>
                  <div className="mx-auto max-w-4xl">
                    <div className="flex items-end gap-2 rounded-2xl border bg-white p-2 focus-within:shadow-[0_0_0_3px_rgba(47,107,62,.08)]" style={{ borderColor: C.line }}>
                      <textarea
                        value={input}
                        onChange={e => setInput(e.target.value)}
                        onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input) } }}
                        rows={1}
                        placeholder={tr("chat_placeholder")}
                        className="min-h-11 flex-1 resize-none bg-transparent px-3 py-2.5 text-sm outline-none"
                      />
                      <button disabled={!input.trim() || typing} onClick={() => send(input)} className="grid h-10 w-10 shrink-0 place-items-center rounded-xl disabled:opacity-35" style={{ background: C.forest, color: C.parchment }}>
                        <ArrowUp size={17} strokeWidth={2.5} />
                      </button>
                    </div>
                    <div className="mt-2 flex items-center justify-between text-[9px]" style={{ color: C.muted }}>
                      <span className="flex items-center gap-3"><ModeSelect jurisdiction={jurisdiction} setJurisdiction={setJurisdiction} /><span>{tr(status)}</span></span><span>{tr("not_legal_advice")}</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </section>

          <div className="shrink-0 border-t bg-white/80 px-4 py-2.5 text-[9px] backdrop-blur-md" style={{ borderColor: C.line, color: C.muted }}>
            <div className="mx-auto flex max-w-4xl items-center gap-2"><Info size={12} /><span>Verify the current law and official source before relying on any result.</span></div>
          </div>
        </main>

        {referenceData && <ReferenceSidebar key={referenceFocus?.chunk_id || "all"} data={referenceData} focus={referenceFocus} onClose={() => { setReferenceData(null); setReferenceFocus(null); }} />}
      </div>
    </ErrorBoundary>
    </LangContext.Provider>
  );
}

export default Research;
