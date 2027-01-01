// Works out which appeal paragraphs are in doubt, using Irys's Blackboard event logic.
// Each faulty passage is a claim that the translation can be trusted. Each appeal paragraph is
// a decision resting on those claims and on earlier paragraphs. Disputing a claim makes the
// Blackboard reopen every decision built on it.
import { applyEvent } from "./irys-blackboard.js";

export function trace(result, rejected = new Set()) {
  const { findings, appeal, links } = result;
  const claim = i => `r${i + 1}`, decision = p => `r${findings.length + p + 1}`;
  const events = [];
  const add = (action, payload) => events.push({
    event_id: `e${events.length + 1}`, revision: events.length + 1, idempotency_key: `k${events.length + 1}`,
    action, request_hash: "", payload, created_at: new Date().toISOString(),
  });
  add("open", { id: "moolpath", task: "Find appeal paragraphs that rest on a faulty translation" });
  findings.forEach(f => add("record", {
    type: "claim", content: `The English of record paragraph ${(f.hi_ids[0] ?? f.en_ids[0]) + 1} can be trusted`,
    provenance: { source_id: "translation", quote: f.en_words || f.en_quote },
  }));
  appeal.forEach((text, p) => add("record", {
    type: "decision", content: text,
    closure_basis: links.filter(x => x.paragraph === p)
      .map(x => x.kind === "relies" ? claim(x.source) : decision(x.source)),
  }));
  findings.forEach((f, i) => rejected.has(i) || add("dispute", { record_id: claim(i), content: f.why }));

  const board = events.reduce(applyEvent, null);
  const status = Object.fromEntries(board.records.map(r => [r.id, r.status]));
  const paragraphs = appeal.map((_, p) => {
    if (status[decision(p)] !== "reopened") return { level: 0, reasons: [] };
    const reasons = links.filter(x => x.paragraph === p &&
      (x.kind === "relies" ? status[claim(x.source)] === "disputed" : status[decision(x.source)] === "reopened"));
    return { level: reasons.some(x => x.kind === "relies") ? 1 : 2, reasons };
  });
  return { board, events, paragraphs };
}
