"use client";

// Replays a recorded engine run (events.jsonl) as a live console. Time is
// compressed by a visible factor — the events themselves are the real run,
// timestamped by the engine, never synthesized here.

import { useEffect, useMemo, useRef, useState } from "react";

interface Ev {
  t: number;
  kind: string;
  encounter?: string;
  scribe?: string;
  turns?: number;
  claims?: number;
  check?: string;
  model?: string;
  claim?: string;
  category?: string;
  severity?: string;
  note_text?: string;
  span?: string | null;
  evidence?: string;
  rule?: string;
  i?: number;
  n?: number;
  supported?: boolean;
  confidence?: number;
  invented?: number;
  dropped?: number;
  flipped?: number;
  unsafe?: number;
  findings?: number;
}

const FIT_MS = 12600; // active replay window inside the 15s clip
const MAX_LINES = 21;

const short = (s: string | undefined, n: number) =>
  !s ? "" : s.length > n ? s.slice(0, n - 1) + "…" : s;

function line(e: Ev): { cls: string; kw: string; body: React.ReactNode } | null {
  switch (e.kind) {
    case "run_start":
      return { cls: "head", kw: "audit", body: <>{e.encounter} · {e.scribe}</> };
    case "parse":
      return { cls: "", kw: "parse", body: <>{e.turns} transcript turns · {e.claims} note claims</> };
    case "check_start":
      return {
        cls: "",
        kw: "check",
        body:
          e.check === "invented" ? (
            <>invented — asking {e.model} for a supporting span per claim</>
          ) : e.check === "flipped" ? (
            <>flipped — negation scan, no model</>
          ) : (
            <>dropped — drugs · doses · allergies, no model</>
          ),
      };
    case "model_call":
      return e.supported
        ? {
            cls: "",
            kw: `${e.i}/${e.n}`,
            body: (
              <>
                <span className="q">“{short(e.claim, 54)}”</span>
                <span className="arr">→</span>
                {e.span} ✓
              </>
            ),
          }
        : {
            cls: "warn",
            kw: `${e.i}/${e.n}`,
            body: (
              <>
                <span className="q">“{short(e.claim, 54)}”</span>
                <span className="arr">→</span>
                no span (conf {e.confidence?.toFixed(2)})
              </>
            ),
          };
    case "finding":
      return {
        cls: e.severity === "unsafe" ? "fail" : "warn",
        kw: e.category ?? "",
        body: e.note_text ? (
          <>
            <span className="q">“{short(e.note_text, 46)}”</span>
            <span className="arr">⇄</span>
            {e.span ?? "--:--"} {short(e.evidence, 52)}
          </>
        ) : (
          <>
            never reached the note
            <span className="arr">⇄</span>
            {e.span ?? "--:--"} {short(e.evidence, 58)}
          </>
        ),
      };
    case "run_end":
      return e.findings === 0
        ? { cls: "okay", kw: "clean", body: <>{e.encounter} — the note matches the recording</> }
        : {
            cls: "head",
            kw: "done",
            body: <>{e.encounter} — {e.findings} findings · {e.unsafe} unsafe</>,
          };
    default:
      return null;
  }
}

const SETTLE_MS = 900; // idle beat before the run starts

export default function Console() {
  const [events, setEvents] = useState<Ev[]>([]);
  const [idx, setIdx] = useState(0);
  const t0 = useRef<number | null>(null);

  useEffect(() => {
    fetch("/api/events").then((r) => r.json()).then(setEvents);
  }, []);

  const scale = useMemo(
    () => (events.length ? (events[events.length - 1].t || 1) / FIT_MS : 1),
    [events],
  );

  // ?t=<ms into the visual timeline> renders that instant and does not animate.
  // The frame recorder steps this param, so capture speed cannot skew playback.
  const fixedT = useMemo(() => {
    if (typeof window === "undefined") return null;
    const v = new URLSearchParams(window.location.search).get("t");
    return v === null ? null : Number(v);
  }, []);

  const idxAt = (visualMs: number) => {
    const runElapsed = Math.max(0, visualMs - SETTLE_MS) * scale;
    let i = 0;
    while (i < events.length && events[i].t <= runElapsed) i++;
    return i;
  };

  useEffect(() => {
    if (!events.length) return;
    // Frame recorder hook: lets record_console.mjs step the timeline without
    // reloading the page. Same code path as ?t= — still replaying the real file.
    (window as unknown as { __setT?: (ms: number) => void }).__setT = (ms) => setIdx(idxAt(ms));
    if (fixedT !== null) {
      setIdx(idxAt(fixedT));
      return;
    }
    const iv = setInterval(() => {
      if (t0.current === null) t0.current = performance.now();
      const i = idxAt(performance.now() - t0.current);
      setIdx(i);
      if (i >= events.length) clearInterval(iv);
    }, 40);
    return () => clearInterval(iv);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [events, scale, fixedT]);

  const seen = events.slice(0, idx);

  const totals = { invented: 0, dropped: 0, flipped: 0, unsafe: 0 };
  for (const e of seen)
    if (e.kind === "finding") {
      totals[e.category as "invented"]++;
      if (e.severity === "unsafe") totals.unsafe++;
    }

  const encounters = useMemo(() => {
    const names: string[] = [];
    for (const e of events) if (e.kind === "run_start" && !names.includes(e.encounter!)) names.push(e.encounter!);
    return names;
  }, [events]);

  const encState = (name: string) => {
    const end = seen.find((e) => e.kind === "run_end" && e.encounter === name);
    if (end)
      return end.findings === 0
        ? { cls: "done-ok", st: "clean ✓" }
        : { cls: "done-bad", st: `${end.findings} findings · ${end.unsafe} unsafe` };
    if (seen.some((e) => e.kind === "run_start" && e.encounter === name))
      return { cls: "running", st: "auditing…" };
    return { cls: "", st: "queued" };
  };

  const lines = seen
    .map((e) => ({ e, r: line(e) }))
    .filter((x): x is { e: Ev; r: NonNullable<ReturnType<typeof line>> } => x.r !== null)
    .slice(-MAX_LINES);

  return (
    <div className="con">
      <div className="con-top">
        <h1 className="brand">
          scribe<span className="tick">check</span>
        </h1>
        <span className="tag-line">audits AI scribe notes against the visit recording</span>
        <span className="chip mono">
          ollama · <b>qwen2.5:14b</b>
        </span>
        <span className="chip replay mono">recorded run · {scale.toFixed(1)}×</span>
      </div>

      <div className="con-body">
        <div className="con-left">
          <div>
            <p className="panel-h">Findings</p>
            <div className="tiles">
              <div className={`tile bad ${totals.invented ? "" : "zero"}`}>
                <div className="k">Invented</div>
                <div className="v">{totals.invented}</div>
              </div>
              <div className={`tile warn ${totals.dropped ? "" : "zero"}`}>
                <div className="k">Dropped</div>
                <div className="v">{totals.dropped}</div>
              </div>
              <div className={`tile bad ${totals.flipped ? "" : "zero"}`}>
                <div className="k">Flipped</div>
                <div className="v">{totals.flipped}</div>
              </div>
              <div className={`tile bad ${totals.unsafe ? "" : "zero"}`}>
                <div className="k">Unsafe</div>
                <div className="v">{totals.unsafe}</div>
              </div>
            </div>
          </div>
          <div>
            <p className="panel-h">Encounters</p>
            <div className="encs">
              {encounters.map((n) => {
                const s = encState(n);
                return (
                  <div key={n} className={`enc-row ${s.cls}`}>
                    <span className="dot" />
                    <span className="nm mono">{n}</span>
                    <span className="st">{s.st}</span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        <div className="con-main">
          <div className="log">
            {lines.map(({ e, r }, i) => (
              <div key={`${e.t}-${i}`} className={`log-line ${r.cls}`}>
                <span className="t">{(e.t / 1000).toFixed(1)}s</span>
                <span className="kw">{r.kw}</span>
                {r.body}
              </div>
            ))}
          </div>
          <div className="con-foot">
            <span>deterministic checks + local model · nothing leaves the machine</span>
            <span className="mono">github.com/myfinancialria/scribecheck</span>
          </div>
        </div>
      </div>
    </div>
  );
}
