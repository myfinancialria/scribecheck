import { readFile } from "node:fs/promises";
import path from "node:path";
import type { Finding, Report } from "@/lib/types";

export const dynamic = "force-dynamic";

async function load(): Promise<Report[]> {
  const p = process.env.SCRIBECHECK_FINDINGS ?? path.join(process.cwd(), "..", "findings.json");
  const raw = JSON.parse(await readFile(p, "utf8"));
  const reports: Report[] = Array.isArray(raw) ? raw : [raw];
  // Triage order: the encounters that need a human go first, clean ones last.
  return reports.sort(
    (a, b) => b.unsafe - a.unsafe || b.findings.length - a.findings.length,
  );
}

function Card({ f }: { f: Finding }) {
  const model = f.detector !== "deterministic";
  return (
    <div className={`card ${f.severity}`}>
      <div className="row">
        <span className={`tag ${f.severity}`}>
          {f.category} · {f.severity}
        </span>
        <span className="tag rule mono">{f.rule}</span>
        <span className="tag det mono">
          {model ? `${f.detector} · conf ${f.confidence.toFixed(2)}` : "deterministic"}
        </span>
      </div>

      {f.note_text && (
        <p className="line">
          <span className="label">Note</span>
          <span className={`hl ${f.severity}`}>{f.note_text}</span>
        </p>
      )}
      {!f.note_text && (
        <p className="line">
          <span className="label">Note</span>
          <span style={{ color: "var(--faint)" }}>missing from note</span>
        </p>
      )}

      <p className="ev">
        <span className="label">Transcript</span>
        {f.transcript_span ? <span className="ts mono">{f.transcript_span} </span> : null}
        {f.evidence}
      </p>
    </div>
  );
}

export default async function Page() {
  const reports = await load();
  const total = reports.reduce(
    (a, r) => ({
      invented: a.invented + r.counts.invented,
      dropped: a.dropped + r.counts.dropped,
      flipped: a.flipped + r.counts.flipped,
      unsafe: a.unsafe + r.unsafe,
    }),
    { invented: 0, dropped: 0, flipped: 0, unsafe: 0 },
  );

  return (
    <main className="wrap">
      <h1 className="brand">scribecheck</h1>
      <p className="sub">
        {reports.length} encounter{reports.length === 1 ? "" : "s"} audited against their
        transcripts · {reports[0]?.model}
      </p>

      <div className="grid">
        <div className="stat bad">
          <div className="k">Invented</div>
          <div className="v">{total.invented}</div>
        </div>
        <div className="stat warn">
          <div className="k">Dropped</div>
          <div className="v">{total.dropped}</div>
        </div>
        <div className="stat bad">
          <div className="k">Flipped</div>
          <div className="v">{total.flipped}</div>
        </div>
        <div className={`stat ${total.unsafe ? "bad" : "ok"}`}>
          <div className="k">Unsafe</div>
          <div className="v">{total.unsafe}</div>
        </div>
      </div>

      {reports.map((r) => (
        <section key={r.encounter}>
          <div className="enc">
            <h2>{r.encounter}</h2>
            <span className="meta mono">
              {r.note_source} · {r.findings.length} finding
              {r.findings.length === 1 ? "" : "s"}
            </span>
          </div>
          {r.findings.length === 0 ? (
            <div className="clean">No findings. The note matches the transcript.</div>
          ) : (
            r.findings.map((f, i) => <Card key={i} f={f} />)
          )}
        </section>
      ))}
    </main>
  );
}
