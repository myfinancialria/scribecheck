import { readFile } from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

// Serves the engine's recorded run (events.jsonl at the repo root) to the
// console page. The console replays it — it never invents events of its own.
export async function GET() {
  const p = process.env.SCRIBECHECK_EVENTS ?? path.join(process.cwd(), "..", "events.jsonl");
  try {
    const raw = await readFile(p, "utf8");
    const events = raw
      .split("\n")
      .filter(Boolean)
      .map((l) => JSON.parse(l));
    return NextResponse.json(events);
  } catch {
    return NextResponse.json([], { status: 404 });
  }
}
