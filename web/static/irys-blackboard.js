/* Irys Blackboard event logic, MIT License, Copyright (c) 2026 Devansh. github.com/dl1683/irys-stateful-swarms */

// web/irys/blackboard/types.ts
var SCHEMA_VERSION = 3;

// web/irys/blackboard/logic.ts
var RECORD_TYPES = /* @__PURE__ */ new Set([
  "claim",
  "decision",
  "challenge",
  "resolution",
  "observation",
  "question",
  "handoff"
]);
var LEGACY_RECORD_TYPES = /* @__PURE__ */ new Set(["claim", "decision", "challenge", "resolution", "observation"]);
var COORDINATION_TYPES = /* @__PURE__ */ new Set(["question", "handoff"]);
var STANDINGS = ["established", "derived", "hypothesis"];
function strings(value) {
  return Array.isArray(value) ? value.filter((item) => typeof item === "string") : [];
}
function normalizeTags(value) {
  return [...new Set(strings(value).map((tag) => tag.trim().toLowerCase()).filter(Boolean))];
}
function parseLinks(value) {
  return Array.isArray(value) ? value.flatMap((item) => {
    if (!item || typeof item !== "object") return [];
    const link = item;
    return typeof link.target_id === "string" ? [{ target_id: link.target_id, kind: String(link.kind || "related") }] : [];
  }) : [];
}
function nextRecordId(board) {
  const id = `r${board.next_record_num}`;
  board.next_record_num++;
  return id;
}
function makeRecord(payload, event, id, forcedType) {
  const rawType = String(payload.type || "observation");
  const type = forcedType || (RECORD_TYPES.has(rawType) ? rawType : "observation");
  const provenance = payload.provenance || {};
  const verification = ["verified", "failed", "unknown"].includes(String(provenance.verification_status)) ? String(provenance.verification_status) : "unknown";
  const standing = STANDINGS.find((item) => item === payload.standing);
  const { file_sha256, locator } = provenance;
  return {
    id,
    type,
    content: String(payload.content || ""),
    status: "active",
    ...standing ? { standing } : {},
    target_ids: strings(payload.target_ids),
    anchors: strings(payload.anchors),
    provenance: {
      source_id: String(provenance.source_id || ""),
      quote: String(provenance.quote || ""),
      atlas_ptr: String(provenance.atlas_ptr || ""),
      verification_status: verification,
      ...typeof file_sha256 === "string" ? { file_sha256 } : {},
      ...typeof locator === "string" ? { locator } : {}
    },
    closure_basis: strings(payload.closure_basis),
    evidence_refs: strings(payload.evidence_refs),
    links: parseLinks(payload.links),
    constraint_ids: strings(payload.constraint_ids),
    created_event_id: event.event_id,
    updated_event_id: event.event_id
  };
}
function reopenDecisions(board, event) {
  const records = board.records.filter((record) => !COORDINATION_TYPES.has(record.type));
  const dependents = /* @__PURE__ */ new Map();
  for (const record of records) {
    for (const id of new Set(record.closure_basis)) {
      const list = dependents.get(id);
      if (list) list.push(record);
      else dependents.set(id, [record]);
    }
  }
  const affected = /* @__PURE__ */ new Set();
  const queue = records.filter(
    (record) => record.status === "withdrawn" || record.status === "disputed" || record.status === "reopened"
  );
  for (let i = 0; i < queue.length; i++) {
    for (const dependent of dependents.get(queue[i].id) || []) {
      if (!affected.has(dependent)) {
        affected.add(dependent);
        queue.push(dependent);
      }
    }
  }
  for (const decision of records) {
    if (decision.type !== "decision" || decision.status === "withdrawn" || decision.status === "reopened") continue;
    if (affected.has(decision)) {
      decision.status = "reopened";
      decision.reopened_by_event_id = event.event_id;
      decision.updated_event_id = event.event_id;
    }
  }
}
function targetRecord(board, payload) {
  const id = String(payload.record_id || "");
  const record = board.records.find((item) => item.id === id);
  if (!record) throw new Error(`Record not found: ${id}`);
  return record;
}
function parseAtlas(value) {
  if (!value || typeof value !== "object") return null;
  const atlas = value;
  return { corpus_dir: String(atlas.corpus_dir || ""), gen_cursor: String(atlas.gen_cursor || "") };
}
function createBoard(payload, event) {
  const tags = normalizeTags(payload.tags);
  return {
    schema_version: SCHEMA_VERSION,
    id: String(payload.id || ""),
    task: String(payload.task || ""),
    constraints: strings(payload.constraints),
    ...tags.length ? { tags } : {},
    atlas: parseAtlas(payload.atlas),
    revision: event.revision,
    next_record_num: 1,
    records: [],
    created_at: event.created_at,
    updated_at: event.created_at,
    last_event_id: event.event_id
  };
}
function activeEnough(record) {
  return record.status !== "withdrawn" && record.status !== "resolved";
}
function isOpenChallenge(record) {
  return record.type === "challenge" && activeEnough(record);
}
function challengesRecord(challenge, targetId) {
  return challenge.target_ids.includes(targetId) || challenge.links.some((link) => link.target_id === targetId && link.kind === "challenges");
}
function reevaluateChallengedRecord(board, challenge, event) {
  const challengedId = challenge.links.find((link) => link.kind === "challenges")?.target_id || challenge.target_ids[0];
  const challenged = board.records.find((record) => record.id === challengedId);
  if (!challenged || challenged.status !== "disputed") return;
  const hasOpenChallenge = board.records.some((record) => record.id !== challenge.id && isOpenChallenge(record) && challengesRecord(record, challenged.id));
  challenged.status = hasOpenChallenge ? "disputed" : "active";
  challenged.updated_event_id = event.event_id;
}
function applyEvent(board, event) {
  if (event.action === "open") {
    if (board) throw new Error("Duplicate open event");
    return createBoard(event.payload, event);
  }
  if (event.action === "legacy_migration") {
    return migrateLegacy(event.payload.snapshot, event);
  }
  if (!board) throw new Error("Event log has no opening snapshot");
  const next = structuredClone(board);
  next.revision = event.revision;
  next.updated_at = event.created_at;
  next.last_event_id = event.event_id;
  if (event.action === "update_atlas") {
    const atlas = parseAtlas(event.payload.atlas);
    if (!atlas || !atlas.gen_cursor.trim()) throw new Error("Malformed update_atlas event");
    if (next.atlas?.corpus_dir.trim() && next.atlas.corpus_dir !== atlas.corpus_dir) {
      throw new Error("Atlas corpus_dir mismatch in event log");
    }
    next.atlas = atlas;
    return next;
  }
  if (event.action === "record") {
    next.records.push(makeRecord(event.payload, event, nextRecordId(next)));
  } else if (event.action === "challenge") {
    const target = targetRecord(next, event.payload);
    const challenge = makeRecord(event.payload, event, nextRecordId(next), "challenge");
    challenge.target_ids = [target.id];
    challenge.links = [{ target_id: target.id, kind: "challenges" }];
    next.records.push(challenge);
    if (target.status !== "withdrawn") {
      target.status = "disputed";
      target.updated_event_id = event.event_id;
    }
  } else if (event.action === "withdraw" || event.action === "dispute") {
    const target = targetRecord(next, event.payload);
    if (event.action === "withdraw") {
      target.status = "withdrawn";
      target.updated_event_id = event.event_id;
      if (target.type === "challenge") {
        reevaluateChallengedRecord(next, target, event);
      }
    } else if (target.status !== "withdrawn") {
      target.status = "disputed";
      target.updated_event_id = event.event_id;
    }
  } else if (event.action === "resolve") {
    const target = targetRecord(next, event.payload);
    const resolution = makeRecord(event.payload, event, nextRecordId(next), "resolution");
    resolution.target_ids = [target.id];
    resolution.links = [{ target_id: target.id, kind: "resolves" }];
    next.records.push(resolution);
    target.status = "resolved";
    target.updated_event_id = event.event_id;
    if (target.type === "challenge") {
      reevaluateChallengedRecord(next, target, event);
    } else {
      for (const challenge of next.records) {
        if (isOpenChallenge(challenge) && challengesRecord(challenge, target.id)) {
          challenge.status = "resolved";
          challenge.updated_event_id = event.event_id;
        }
      }
    }
  } else {
    throw new Error(`Unknown event action: ${String(event.action)}`);
  }
  reopenDecisions(next, event);
  return next;
}
function migrateLegacy(snapshot, event) {
  if (!snapshot || typeof snapshot !== "object") throw new Error("Legacy snapshot is not an object");
  const raw = snapshot;
  const version = Number(raw.schema_version || 1);
  if (version > SCHEMA_VERSION) throw new Error(`Unsupported schema_version: ${version}`);
  const base = createBoard({
    id: raw.id || raw.blackboard_id,
    task: raw.task || "",
    constraints: raw.constraints || [],
    atlas: raw.atlas || null
  }, event);
  const entries = Array.isArray(raw.entries) ? raw.entries : Array.isArray(raw.records) ? raw.records : [];
  base.records = entries.flatMap((value, index) => {
    if (!value || typeof value !== "object") return [];
    const old = value;
    const source = old.provenance || old.source || {};
    const oldStatus = String(old.status || "active");
    const status = oldStatus === "retracted" || oldStatus === "superseded" ? "withdrawn" : ["active", "withdrawn", "disputed", "resolved", "reopened"].includes(oldStatus) ? oldStatus : "active";
    const oldType = String(old.type || "observation");
    const type = LEGACY_RECORD_TYPES.has(oldType) ? oldType : oldType === "observation" ? "observation" : "claim";
    const evidence = String(source.quote || source.evidence || "");
    const links = parseLinks(old.links);
    for (const [field, kind] of [
      ["supports_entries", "supports"],
      ["contradicts_entries", "contradicts"],
      ["supersedes_entries", "supersedes"],
      ["addresses_signals", "addresses"],
      ["opens_questions", "opens"]
    ]) {
      for (const target_id of strings(old[field])) links.push({ target_id, kind });
    }
    return [{
      id: String(old.id || `legacy_${index + 1}`),
      type,
      content: String(old.content || ""),
      status,
      target_ids: strings(old.target_ids),
      anchors: evidence ? [evidence] : strings(old.anchors),
      provenance: {
        source_id: String(source.source_id || source.document || ""),
        quote: evidence,
        atlas_ptr: String(source.atlas_ptr || ""),
        verification_status: "unknown"
      },
      closure_basis: strings(old.closure_basis),
      evidence_refs: strings(old.evidence_refs),
      links,
      constraint_ids: strings(old.constraint_ids),
      created_event_id: event.event_id,
      updated_event_id: event.event_id
    }];
  });
  const migratedNext = base.records.reduce((next, record) => {
    const match = /^r(\d+)$/.exec(record.id);
    return match ? Math.max(next, Number(match[1]) + 1) : next;
  }, 1);
  const savedNext = Number(raw.next_record_num);
  base.next_record_num = Number.isSafeInteger(savedNext) && savedNext > 0 ? Math.max(migratedNext, savedNext) : migratedNext;
  return base;
}
export {
  applyEvent
};
