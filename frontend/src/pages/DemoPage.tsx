import { useState, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowLeft, CodeXml, UploadCloud, AlertCircle,
  BrainCircuit, Loader2, Zap, Shield, Terminal,
  CheckCircle2, XCircle, ChevronRight, FileCode2,
  Activity, ScanSearch
} from 'lucide-react';
import { VideoBackground } from '@/components/ui/VideoBackground';

interface DemoPageProps {
  demoUrl: string;
  onNavigate: (path: string) => void;
  onOpenDemo: () => void;
}

const CLASS_DESCRIPTIONS: Record<string, string> = {
  SIGFPE: "Floating point exception — divide by zero or illegal arithmetic operation.",
  NZEC: "Non-zero exit code — runtime crash or abnormal termination.",
  LOGICAL: "Logic error — code runs but produces incorrect output.",
  SYNTAX: "Syntax error — grammar or structural violations prevent compilation.",
  SIGSEGV: "Segmentation fault — illegal memory access or null pointer dereference.",
  SIGABRT: "Abort signal — assertion failure, double-free, or heap corruption.",
  SEMANTIC: "Semantic error — syntactically valid but logically contradictory code.",
  LINKER: "Linker error — undefined references or missing symbol definitions.",
  NO_ERROR: "No defect detected — code appears clean and structurally sound.",
};

const CLASS_COLORS: Record<string, string> = {
  SIGFPE: "#ff6b35",
  NZEC: "#e63946",
  LOGICAL: "#f4a261",
  SYNTAX: "#e76f51",
  SIGSEGV: "#c77dff",
  SIGABRT: "#ff4d6d",
  SEMANTIC: "#ffd166",
  LINKER: "#06d6a0",
  NO_ERROR: "#52fa7c",
};

const CLASS_ICONS: Record<string, string> = {
  SIGFPE: "÷", NZEC: "⚠", LOGICAL: "◈",
  SYNTAX: "{}", SIGSEGV: "⛔", SIGABRT: "✕",
  SEMANTIC: "≠", LINKER: "⚡", NO_ERROR: "✓",
};

// ── Line numbers ─────────────────────────────────────────────────────────────
function LineNumbers({ count }: { count: number }) {
  return (
    <div className="select-none pr-4 text-right border-r border-white/[0.06] mr-4 shrink-0" style={{ minWidth: '2.5rem' }}>
      {Array.from({ length: Math.max(count, 1) }).map((_, i) => (
        <div key={i} className="text-white/15 text-xs leading-[1.625rem] font-mono tabular-nums">{i + 1}</div>
      ))}
    </div>
  );
}

// ── Floating ambient particles ────────────────────────────────────────────────
function AmbientParticles() {
  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none opacity-60">
      {Array.from({ length: 14 }).map((_, i) => (
        <motion.div
          key={i}
          className="absolute rounded-full"
          style={{
            width: i % 4 === 0 ? 3 : 2,
            height: i % 4 === 0 ? 3 : 2,
            background: i % 3 === 0 ? '#a855f7' : i % 3 === 1 ? '#06b6d4' : '#ec4899',
            left: `${(i * 7.5) % 100}%`,
            top: `${(i * 13.3) % 100}%`,
          }}
          animate={{ y: [0, -25, 0], opacity: [0.1, 0.6, 0.1] }}
          transition={{ duration: 3 + (i % 3), repeat: Infinity, delay: i * 0.25, ease: 'easeInOut' }}
        />
      ))}
    </div>
  );
}

// ── Backend URL ───────────────────────────────────────────────────────────────
const BACKEND_URL = "http://127.0.0.1:5000";

// ── Rules Fired section ───────────────────────────────────────────────────────
function RulesFired({ rules, color }: { rules: string[]; color: string }) {
  if (!rules || rules.length === 0) return null;

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.35 }}
    >
      {/* Section header */}
      <div className="flex items-center gap-2 mb-3">
        <ScanSearch className="w-3 h-3" style={{ color }} />
        <h4 className="text-[9px] font-mono font-bold text-white/30 uppercase tracking-[0.18em]">
          Possible Error Causes
        </h4>
      </div>

      {/* Rule items */}
      <div className="flex flex-col gap-2">
        {rules.map((rule, idx) => (
          <motion.div
            key={idx}
            initial={{ opacity: 0, x: 10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.38 + idx * 0.07 }}
            className="flex items-start gap-3 px-3.5 py-3 rounded-xl border"
            style={{
              background: `${color}08`,
              borderColor: `${color}20`,
            }}
          >
            {/* Bullet */}
            <div
              className="mt-0.5 w-1.5 h-1.5 rounded-full shrink-0"
              style={{ background: color, boxShadow: `0 0 5px ${color}80` }}
            />
            {/* Rule text — strip backticks for cleaner display */}
            <p
              className="text-[11px] font-mono leading-relaxed"
              style={{ color: 'rgba(255,255,255,0.6)' }}
              dangerouslySetInnerHTML={{
                __html: rule.replace(
                  /`([^`]+)`/g,
                  `<span style="color:${color};background:${color}18;padding:0 4px;border-radius:4px;font-weight:600">$1</span>`
                ),
              }}
            />
          </motion.div>
        ))}
      </div>
    </motion.div>
  );
}

// ── Main DemoPage ─────────────────────────────────────────────────────────────
export function DemoPage({ onNavigate }: DemoPageProps) {
  const [activeTab, setActiveTab] = useState<'code' | 'file'>('code');
  const [backendStatus, setBackendStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const [code, setCode] = useState(
`#include <iostream>
using namespace std;

int main() {
    int arr[5] = {10, 20, 30, 40, 50};
    int* ptr = arr;

    for (int i = 0; i <= 5; i++) {
        cout << *(ptr + i) << endl;
    }

    return 0;
}`
  );
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [results, setResults] = useState<{
    pred_class: string;
    confidence: number;
    all_probs: Record<string, number>;
    rules: string[];           // ← added
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lineCount, setLineCount] = useState(12);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    setLineCount(Math.max(code.split('\n').length, 1));
  }, [code]);

  // ── Backend health probe ────────────────────────────────────────────────────
  useEffect(() => {
    const check = async () => {
      try {
        const res = await fetch(`${BACKEND_URL}/health`, { signal: AbortSignal.timeout(4000) });
        setBackendStatus(res.ok ? 'online' : 'offline');
      } catch {
        setBackendStatus('offline');
      }
    };
    check();
    const id = setInterval(check, 15_000);
    return () => clearInterval(id);
  }, []);

  const handleAnalyze = async () => {
    setIsAnalyzing(true);
    setError(null);
    setResults(null);

    try {
      const response = await fetch(`${BACKEND_URL}/predict`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || "Failed to analyze code");
      }

      setResults({
        pred_class:  data.class,
        confidence:  data.confidence * 100,
        all_probs:   data.probs,
        rules:       data.rules ?? [],   // ← capture rules from API
      });

    } catch (err: any) {
      console.error(err);
      setError(err.message || "Backend connection failed");
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    setCode(await f.text());
    setActiveTab('code');
  };

  const cc = results ? (CLASS_COLORS[results.pred_class] ?? '#7c83fd') : '#7c83fd';
  const isClean = results?.pred_class === 'NO_ERROR';

  return (
    <main className="min-h-screen bg-transparent text-foreground">
      <VideoBackground />

      <div className="relative z-10 mx-auto flex min-h-screen w-full max-w-[1440px] flex-col px-4 sm:px-6 lg:px-8 py-5 gap-6">

        {/* ── Nav ─────────────────────────────────────────────────────────── */}
        <motion.nav
          initial={{ opacity: 0, y: -16 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex items-center justify-between"
        >
          <button
            type="button"
            onClick={() => onNavigate('/')}
            className="group inline-flex items-center gap-2 rounded-2xl border border-white/10 bg-black/30 backdrop-blur-xl px-4 py-2.5 text-sm font-medium text-white/60 transition-all duration-300 hover:border-purple-500/40 hover:bg-purple-500/10 hover:text-white hover:shadow-[0_0_20px_rgba(168,85,247,0.1)]"
          >
            <ArrowLeft className="h-4 w-4 transition-transform group-hover:-translate-x-0.5" />
            Back
          </button>

          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-black/30 backdrop-blur-xl border border-white/10">
              {backendStatus === 'checking' && <div className="w-1.5 h-1.5 rounded-full bg-yellow-400 animate-pulse" />}
              {backendStatus === 'online'   && <div className="w-1.5 h-1.5 rounded-full bg-green-400 shadow-[0_0_6px_#4ade80] animate-pulse" />}
              {backendStatus === 'offline'  && <div className="w-1.5 h-1.5 rounded-full bg-red-400 shadow-[0_0_6px_#f87171]" />}
              <span className="text-[11px] font-mono text-white/50">
                {backendStatus === 'checking' ? 'Connecting…' : backendStatus === 'online' ? 'Model Active' : 'Backend Offline'}
              </span>
            </div>
            <div className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-black/30 backdrop-blur-xl border border-white/10">
              <Shield className="w-3 h-3 text-purple-400" />
              <span className="text-[11px] font-mono text-white/50">9-Class Detector</span>
            </div>
          </div>
        </motion.nav>

        {/* ── Hero ────────────────────────────────────────────────────────── */}
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="text-center"
        >
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full border border-purple-500/25 bg-purple-500/10 backdrop-blur-xl text-[10px] font-mono text-purple-300 uppercase tracking-[0.2em] mb-3">
            <Zap className="w-2.5 h-2.5" />
            DEFECTRA AI · LIVE WORKSPACE
          </div>
          <h1 className="text-3xl sm:text-4xl md:text-5xl font-black text-white tracking-tight leading-tight">
            Code{' '}
            <span style={{ background: 'linear-gradient(135deg, #c084fc, #818cf8, #38bdf8)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>
              Analysis
            </span>
            {' '}Engine
          </h1>
          <p className="text-white/35 text-sm mt-2 max-w-md mx-auto leading-relaxed">
            Paste your C/C++ source. Our hybrid CodeBERT + GCN model classifies defects across 9 categories.
          </p>
        </motion.div>

        {/* ── Two-Column Grid ──────────────────────────────────────────────── */}
        <div className="grid lg:grid-cols-12 gap-5 flex-1 min-h-0">

          {/* ═══ LEFT ═══ */}
          <motion.div
            initial={{ opacity: 0, x: -30 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.15, type: 'spring', stiffness: 120 }}
            className="lg:col-span-7 flex flex-col min-h-0"
          >
            <div
              className="relative rounded-2xl border border-white/[0.07] bg-black/50 backdrop-blur-2xl flex flex-col flex-1 overflow-hidden"
              style={{ boxShadow: '0 0 0 1px rgba(255,255,255,0.03), 0 32px 80px rgba(0,0,0,0.6)' }}
            >
              <AmbientParticles />

              {/* Window chrome */}
              <div className="relative z-10 flex items-center justify-between px-5 py-3 border-b border-white/[0.06] bg-white/[0.015] shrink-0">
                <div className="flex items-center gap-1.5">
                  <div className="w-2.5 h-2.5 rounded-full bg-[#ff5f57]" />
                  <div className="w-2.5 h-2.5 rounded-full bg-[#febc2e]" />
                  <div className="w-2.5 h-2.5 rounded-full bg-[#28c840]" />
                </div>
                <div className="flex items-center gap-0.5 bg-white/[0.04] rounded-xl p-1 border border-white/[0.06]">
                  {[
                    { key: 'code', icon: Terminal, label: 'Editor' },
                    { key: 'file', icon: UploadCloud, label: 'Upload' },
                  ].map((tab) => (
                    <button
                      key={tab.key}
                      onClick={() => setActiveTab(tab.key as 'code' | 'file')}
                      className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-medium transition-all duration-300 ${
                        activeTab === tab.key
                          ? 'bg-white/10 text-white shadow-[0_1px_0_rgba(255,255,255,0.1)]'
                          : 'text-white/35 hover:text-white/60'
                      }`}
                    >
                      <tab.icon className="w-3 h-3" />
                      {tab.label}
                    </button>
                  ))}
                </div>
                <div className="text-[10px] font-mono text-white/20 tracking-widest uppercase">
                  {activeTab === 'code' ? 'source.cpp' : 'file upload'}
                </div>
              </div>

              {/* Editor area */}
              <div className="relative z-10 flex-1 flex flex-col overflow-hidden">
                <AnimatePresence mode="wait">
                  {activeTab === 'code' ? (
                    <motion.div
                      key="editor"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={{ opacity: 0 }}
                      className="flex-1 flex overflow-auto p-5"
                      style={{ fontFamily: "'JetBrains Mono', 'IBM Plex Mono', 'Fira Code', monospace" }}
                    >
                      <LineNumbers count={lineCount} />
                      <textarea
                        ref={textareaRef}
                        value={code}
                        onChange={(e) => setCode(e.target.value)}
                        className="flex-1 bg-transparent text-[#cdd6f4] text-sm leading-[1.625rem] focus:outline-none resize-none"
                        spellCheck={false}
                        placeholder="// Paste your C or C++ code here..."
                        style={{ minHeight: '300px' }}
                      />
                    </motion.div>
                  ) : (
                    <motion.div
                      key="upload"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={{ opacity: 0 }}
                      className="flex-1 flex items-center justify-center p-8"
                    >
                      <label className="relative w-full max-w-sm cursor-pointer">
                        <div className="group border-2 border-dashed border-white/10 hover:border-purple-500/40 rounded-2xl flex flex-col items-center justify-center p-14 bg-white/[0.02] transition-all duration-500 hover:bg-purple-500/[0.04]">
                          <input type="file" accept=".c,.cpp,.h,.txt" onChange={handleFileUpload} className="sr-only" />
                          <motion.div
                            className="w-16 h-16 rounded-2xl flex items-center justify-center mb-5"
                            style={{ background: 'linear-gradient(135deg, rgba(124,58,237,0.2), rgba(6,182,212,0.2))', border: '1.5px solid rgba(168,85,247,0.3)', boxShadow: '0 0 30px rgba(124,58,237,0.15)' }}
                            whileHover={{ scale: 1.08 }}
                          >
                            <FileCode2 className="w-7 h-7 text-purple-400" />
                          </motion.div>
                          <p className="text-white/70 font-semibold text-sm mb-1">Drop source file here</p>
                          <p className="text-white/30 text-xs font-mono">.c · .cpp · .h · .txt</p>
                        </div>
                      </label>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>

              {/* Footer action bar */}
              <div className="relative z-10 px-5 py-4 border-t border-white/[0.06] bg-white/[0.015] shrink-0 flex items-center justify-between gap-4">
                <div className="hidden sm:flex items-center gap-4 text-[10px] font-mono text-white/25">
                  <span>{lineCount} {lineCount === 1 ? 'line' : 'lines'}</span>
                  <span className="text-white/10">·</span>
                  <span>{code.length} chars</span>
                  <span className="text-white/10">·</span>
                  <span>C/C++</span>
                </div>
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.97 }}
                  onClick={handleAnalyze}
                  disabled={isAnalyzing || !code.trim()}
                  className="relative group inline-flex items-center gap-2 px-7 py-2.5 rounded-xl font-semibold text-sm text-white overflow-hidden transition-all duration-300 disabled:opacity-40 disabled:cursor-not-allowed ml-auto"
                  style={{ background: 'linear-gradient(135deg, #6d28d9 0%, #7c3aed 40%, #0891b2 100%)', boxShadow: '0 0 24px rgba(109,40,217,0.35), 0 0 48px rgba(8,145,178,0.1)' }}
                >
                  <span className="absolute inset-0 bg-gradient-to-r from-white/0 via-white/15 to-white/0 translate-x-[-200%] group-hover:translate-x-[200%] transition-transform duration-700 pointer-events-none" />
                  {isAnalyzing ? (
                    <><Loader2 className="w-4 h-4 animate-spin" /> Analyzing...</>
                  ) : (
                    <><BrainCircuit className="w-4 h-4" /> Analyze Code <ChevronRight className="w-4 h-4 opacity-60" /></>
                  )}
                </motion.button>
              </div>
            </div>
          </motion.div>

          {/* ═══ RIGHT ═══ */}
          <motion.div
            initial={{ opacity: 0, x: 30 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.2, type: 'spring', stiffness: 120 }}
            className="lg:col-span-5 flex flex-col min-h-0"
          >
            <div
              className="rounded-2xl border border-white/[0.07] bg-black/50 backdrop-blur-2xl flex flex-col flex-1 overflow-hidden"
              style={{ boxShadow: '0 0 0 1px rgba(255,255,255,0.03), 0 32px 80px rgba(0,0,0,0.6)' }}
            >
              {/* Panel header */}
              <div className="px-5 py-3 border-b border-white/[0.06] bg-white/[0.015] flex items-center justify-between shrink-0">
                <div className="flex items-center gap-2">
                  <Activity className="w-3.5 h-3.5 text-cyan-400/70" />
                  <span className="text-[10px] font-mono text-white/40 uppercase tracking-[0.15em]">Analysis Output</span>
                </div>
                <AnimatePresence>
                  {results && (
                    <motion.div
                      initial={{ opacity: 0, scale: 0.8 }}
                      animate={{ opacity: 1, scale: 1 }}
                      className="flex items-center gap-1.5"
                    >
                      <div className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: cc, boxShadow: `0 0 6px ${cc}` }} />
                      <span className="text-[10px] font-mono font-bold" style={{ color: cc }}>
                        {isClean ? 'PASS' : 'DEFECT FOUND'}
                      </span>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>

              {/* Panel body — scrollable */}
              <div className="flex-1 overflow-y-auto p-5">
                <AnimatePresence mode="wait">

                  {/* Error state */}
                  {error ? (
                    <motion.div
                      key="error"
                      initial={{ opacity: 0, scale: 0.94 }}
                      animate={{ opacity: 1, scale: 1 }}
                      exit={{ opacity: 0 }}
                      className="h-full flex flex-col items-center justify-center text-center p-8"
                    >
                      <div className="w-14 h-14 rounded-2xl flex items-center justify-center mb-5" style={{ background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.25)', boxShadow: '0 0 30px rgba(239,68,68,0.1)' }}>
                        <XCircle className="w-6 h-6 text-red-400" />
                      </div>
                      <p className="text-red-300 font-semibold text-sm mb-2">Connection Error</p>
                      <p className="text-red-200/50 text-xs max-w-[240px] leading-relaxed">{error}</p>
                      <button onClick={handleAnalyze} className="mt-5 px-4 py-1.5 rounded-xl bg-red-500/10 border border-red-500/25 text-red-300 text-xs font-medium hover:bg-red-500/20 transition-colors">
                        Retry
                      </button>
                    </motion.div>

                  /* Empty state */
                  ) : !results ? (
                    <motion.div
                      key="empty"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={{ opacity: 0 }}
                      className="h-full flex flex-col items-center justify-center text-center p-8"
                    >
                      <div className="relative mb-7">
                        <div className="w-[72px] h-[72px] rounded-2xl bg-gradient-to-br from-purple-500/10 to-cyan-500/10 border border-white/[0.07] flex items-center justify-center">
                          <CodeXml className="w-8 h-8 text-white/20" />
                        </div>
                        <motion.div
                          className="absolute inset-0 rounded-2xl border border-purple-500/20"
                          animate={{ scale: [1, 1.4, 1], opacity: [0.5, 0, 0.5] }}
                          transition={{ duration: 2.5, repeat: Infinity }}
                        />
                      </div>
                      <p className="text-white/50 font-semibold text-sm mb-2">Awaiting Analysis</p>
                      <p className="text-white/25 text-xs max-w-[200px] leading-relaxed">
                        Paste C/C++ code and click <span className="font-mono text-purple-400/70">Analyze</span> to get defect predictions.
                      </p>
                    </motion.div>

                  /* Results state */
                  ) : (
                    <motion.div
                      key="results"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      exit={{ opacity: 0 }}
                      className="flex flex-col gap-5"
                    >
                      {/* ── Verdict card ─────────────────────────────────── */}
                      <motion.div
                        initial={{ opacity: 0, y: 16 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="relative rounded-2xl border p-5 overflow-hidden"
                        style={{ borderColor: `${cc}28`, background: `linear-gradient(135deg, ${cc}0a 0%, ${cc}04 100%)`, boxShadow: `0 0 50px ${cc}0d` }}
                      >
                        <div className="absolute top-0 left-0 right-0 h-[1.5px]" style={{ background: `linear-gradient(90deg, transparent, ${cc}, transparent)` }} />
                        <div className="flex items-start justify-between mb-4">
                          <div>
                            <div className="flex items-center gap-2 mb-2.5">
                              {isClean
                                ? <CheckCircle2 className="w-4 h-4 text-green-400" />
                                : <AlertCircle className="w-4 h-4" style={{ color: cc }} />
                              }
                              <span className="text-[10px] font-mono font-bold uppercase tracking-[0.18em]" style={{ color: isClean ? '#4ade80' : cc }}>
                                {isClean ? 'Clean Code' : 'Defect Identified'}
                              </span>
                            </div>
                            <h2 className="text-2xl font-black font-mono tracking-tight" style={{ color: cc }}>
                              {results.pred_class}
                            </h2>
                          </div>
                          {/* Confidence ring */}
                          <div className="relative shrink-0">
                            <svg width="62" height="62" viewBox="0 0 62 62">
                              <circle cx="31" cy="31" r="27" fill="none" stroke="rgba(255,255,255,0.05)" strokeWidth="4" />
                              <motion.circle
                                cx="31" cy="31" r="27" fill="none"
                                stroke={cc} strokeWidth="4" strokeLinecap="round"
                                strokeDasharray={`${2 * Math.PI * 27}`}
                                initial={{ strokeDashoffset: 2 * Math.PI * 27 }}
                                animate={{ strokeDashoffset: 2 * Math.PI * 27 * (1 - results.confidence / 100) }}
                                transition={{ duration: 1.4, ease: 'easeOut' }}
                                transform="rotate(-90 31 31)"
                              />
                            </svg>
                            <div className="absolute inset-0 flex flex-col items-center justify-center">
                              <span className="text-xs font-black font-mono leading-none" style={{ color: cc }}>{results.confidence.toFixed(0)}</span>
                              <span className="text-[8px] text-white/30 font-mono">%</span>
                            </div>
                          </div>
                        </div>
                        <p className="text-xs text-white/55 leading-relaxed bg-black/25 px-3.5 py-3 rounded-xl border border-white/[0.05]">
                          {CLASS_DESCRIPTIONS[results.pred_class]}
                        </p>
                      </motion.div>

                      {/* ── Possible Error Causes ─────────────────────────── */}
                      <RulesFired rules={results.rules} color={cc} />

                      {/* ── Probability bars ──────────────────────────────── */}
                      <div>
                        <h4 className="text-[9px] font-mono font-bold text-white/30 uppercase tracking-[0.18em] mb-3">Probability Distribution</h4>
                        <div className="flex flex-col gap-2">
                          {Object.entries(results.all_probs)
                            .sort((a, b) => b[1] - a[1])
                            .map(([cls, prob], idx) => {
                              const pct = prob * 100;
                              const c = CLASS_COLORS[cls] ?? '#8a94a6';
                              const isTop = cls === results.pred_class;
                              const icon = CLASS_ICONS[cls] ?? '?';
                              return (
                                <motion.div
                                  key={cls}
                                  initial={{ opacity: 0, x: 16 }}
                                  animate={{ opacity: 1, x: 0 }}
                                  transition={{ delay: 0.06 * idx, duration: 0.3 }}
                                  className={`flex items-center gap-3 px-3 py-2.5 rounded-xl transition-all duration-300 ${isTop ? 'bg-white/[0.05] border border-white/[0.08]' : 'hover:bg-white/[0.02]'}`}
                                >
                                  <div
                                    className="w-7 h-7 rounded-lg flex items-center justify-center text-[11px] font-bold shrink-0 tabular-nums"
                                    style={{ background: isTop ? `${c}1a` : 'rgba(255,255,255,0.03)', color: isTop ? c : 'rgba(255,255,255,0.2)', border: isTop ? `1px solid ${c}35` : '1px solid rgba(255,255,255,0.05)' }}
                                  >
                                    {icon}
                                  </div>
                                  <div className="flex-1 min-w-0">
                                    <div className="flex justify-between items-center mb-1.5">
                                      <span className="text-[11px] font-mono font-bold" style={{ color: isTop ? c : '#4a5568' }}>{cls}</span>
                                      <span className={`text-[10px] font-mono tabular-nums ${isTop ? 'text-white font-bold' : 'text-white/30'}`}>{pct.toFixed(1)}%</span>
                                    </div>
                                    <div className="h-1 w-full bg-white/[0.04] rounded-full overflow-hidden">
                                      <motion.div
                                        initial={{ width: 0 }}
                                        animate={{ width: `${pct}%` }}
                                        transition={{ duration: 0.8, delay: 0.06 * idx, ease: 'easeOut' }}
                                        className="h-full rounded-full"
                                        style={{ background: isTop ? `linear-gradient(90deg, ${c}, ${c}cc)` : c, opacity: isTop ? 1 : 0.25, boxShadow: isTop ? `0 0 6px ${c}80` : 'none' }}
                                      />
                                    </div>
                                  </div>
                                </motion.div>
                              );
                            })}
                        </div>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>

              {/* Panel footer */}
              <div className="px-5 py-2.5 border-t border-white/[0.06] bg-white/[0.015] shrink-0 flex items-center justify-between">
                <span className="text-[9px] font-mono text-white/20 uppercase tracking-widest">CodeBERT + GCN · LoRA</span>
                <span className="text-[9px] font-mono text-white/20 uppercase tracking-widest">Defectra AI v1.0</span>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    </main>
  );
}
