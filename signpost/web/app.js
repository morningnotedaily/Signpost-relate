/* Signpost UI: one page, no framework, no network beyond this server. */

const KIND_COLOR = {
  Decision: "#62a8ff",
  Incident: "#ff9f66",
  Doc: "#7ee787",
  Person: "#c9a2ff",
  Service: "#4fd6d0",
  Task: "#ff7ab2",
};

const state = {
  boot: null,
  ctx: null,
  taskId: "T-101",
  budget: 1200,
  selected: null,
};

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

async function get(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

/* ---------------- boot ---------------- */

async function boot() {
  state.boot = await get("/api/bootstrap");
  $("relversion").textContent = state.boot.relate;
  $("nodecount").textContent = state.boot.stats.nodes;
  $("edgecount").textContent = state.boot.stats.relationships;
  $("storepath").textContent = state.boot.store;
  renderTasks(state.boot.tasks);
  await loadContext(state.taskId);
}

function renderTasks(tasks) {
  const list = $("tasks");
  list.innerHTML = "";
  for (const t of tasks) {
    const li = document.createElement("li");
    li.className = "task" + (t.id === state.taskId ? " active" : "");
    li.dataset.id = t.id;
    li.innerHTML = `
      <div class="tid">${esc(t.id)}</div>
      <div class="ttitle">${esc(t.title)}</div>
      <div class="ttargets">${t.targets.map(esc).join(" · ")}</div>`;
    li.onclick = () => {
      state.taskId = t.id;
      state.selected = null;
      [...list.children].forEach((c) => c.classList.toggle("active", c.dataset.id === t.id));
      loadContext(t.id);
    };
    list.appendChild(li);
  }
}

/* ---------------- the pack ---------------- */

async function loadContext(taskId) {
  const ctx = await get(`/api/context?task=${encodeURIComponent(taskId)}&budget=${state.budget}`);
  state.ctx = ctx;
  renderPack(ctx);
  renderGraph(ctx);
  $("empty").style.display = "none";
}

function renderPack(ctx) {
  const task = ctx.task;
  $("packtitle").textContent = task.title;
  $("packsub").textContent = task.summary;
  $("usedtok").textContent = ctx.used_tokens;
  $("budgettok").textContent = ctx.budget;
  $("budgetval").textContent = ctx.budget;
  const pct = Math.min(100, (ctx.used_tokens / ctx.budget) * 100);
  $("meterfill").style.width = pct + "%";

  renderSignals(ctx);

  const ol = $("items");
  ol.innerHTML = "";
  const items = ctx.items.filter((i) => i.included);
  const cut = ctx.items.length - items.length;
  const cutline = $("cutline");
  if (cut > 0) {
    cutline.hidden = false;
    cutline.textContent =
      `${cut} connected item${cut > 1 ? "s" : ""} stayed out — over the ${ctx.budget}-token budget. ` +
      `The graph keeps them one slider-step away.`;
  } else {
    cutline.hidden = true;
  }
  items.forEach((item, idx) => {
    const li = document.createElement("li");
    li.className = "item" + (item.included ? "" : " trimmed");
    li.style.setProperty("--kind", KIND_COLOR[item.kind] || "#444");
    li.style.animationDelay = `${Math.min(idx * 22, 300)}ms`;
    li.dataset.id = item.id;

    const meta = item.meta || {};
    const badges = [];
    if (meta.status) badges.push(`<span class="badge ${esc(meta.status)}">${esc(meta.status)}</span>`);
    if (meta.severity) badges.push(`<span class="badge ${esc(meta.severity)}">${esc(meta.severity)}</span>`);
    if (item.flags.includes("cites-superseded")) badges.push(`<span class="badge flag">stale citation</span>`);
    if (item.flags.includes("documents-deprecated")) badges.push(`<span class="badge flag">deprecated target</span>`);
    if (item.flags.includes("trimmed")) badges.push(`<span class="badge">over budget</span>`);

    const date = meta.date ? `<span class="nid">${esc(meta.date)}</span>` : "";
    li.innerHTML = `
      <div class="row">
        <span class="kind">${esc(item.kind)}</span>
        <span class="nid">${esc(item.id)}</span>
        ${date}
        <span class="badges">
          ${badges.join("")}
          <span class="score">${item.score.toFixed(2)}</span>
        </span>
      </div>
      <h3>${esc(item.title)}</h3>
      <p>${esc(item.summary)}</p>
      <div class="why">${whyHtml(item)}</div>`;
    li.addEventListener("mouseenter", () => highlight(item));
    li.addEventListener("click", () => select(item));
    ol.appendChild(li);
  });
}

function whyHtml(item) {
  const parts = [`<b>${esc(item.path[0].id)}</b>`];
  for (const step of item.path.slice(1)) {
    const rel = step.rel;
    const left = rel.arrow === "right" ? "&minus;&minus;" : "&larr;&minus;";
    const right = rel.arrow === "right" ? "&rarr;" : "&minus;";
    parts.push(`<span class="arrow">${left}${esc(rel.type)}${right}</span> <b>${esc(step.id)}</b>`);
  }
  return parts.join(" ");
}

function renderSignals(ctx) {
  const box = $("signals");
  box.innerHTML = "";
  const notes = ctx.notes || {};

  for (const o of (notes.owners || []).slice(0, 2)) {
    box.appendChild(sig("good", "#7ee787", `Ask <b>${esc(o.name)}</b> · ${esc(o.role)}`));
  }
  const sup = (notes.superseded || []).filter((n) => n.successor);
  const best = sup.filter((n) => n.successor_in_pack).slice(0, 1);
  for (const n of (best.length ? best : sup.slice(0, 1))) {
    box.appendChild(sig("bad", "#ff6b6b",
      `<b>${esc(n.id)}</b> superseded by <b>${esc(n.successor.id)}</b>`));
  }
  for (const s of (notes.stale_docs || []).slice(0, 1)) {
    box.appendChild(sig("warn", "#ffcc66",
      `<b>${esc(s.doc_title)}</b> still cites ${esc(s.cites)}`));
  }
  for (const g of (notes.doc_gaps || []).slice(0, 1)) {
    box.appendChild(sig("", "#8b97a6", `no docs: <b>${esc(g.name)}</b>`));
  }
}

function sig(cls, color, html) {
  const el = document.createElement("div");
  el.className = "sig " + cls;
  el.innerHTML = `<span class="swatch" style="background:${color}"></span>${html}`;
  return el;
}

/* ---------------- the graph ---------------- */

function bfsDepth(ids, edges, root) {
  const adj = new Map(ids.map((id) => [id, []]));
  for (const e of edges) {
    if (!adj.has(e.source) || !adj.has(e.target)) continue;
    adj.get(e.source).push(e.target);
    adj.get(e.target).push(e.source);
  }
  const depth = new Map([[root, 0]]);
  const queue = [root];
  while (queue.length) {
    const cur = queue.shift();
    for (const nxt of adj.get(cur) || []) {
      if (!depth.has(nxt)) {
        depth.set(nxt, depth.get(cur) + 1);
        queue.push(nxt);
      }
    }
  }
  return depth;
}

function renderGraph(ctx) {
  const svg = $("graph");
  const box = svg.getBoundingClientRect();
  const W = 430, H = Math.max(420, Math.round((W * box.height) / Math.max(1, box.width)));
  const cx = W / 2, cy = H / 2;
  svg.innerHTML = "";
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);

  const top = ctx.items.filter((i) => i.included).slice(0, 8);
  const keep = new Set([ctx.task.id, ...ctx.task.targets, ...top.map((i) => i.id)]);
  for (const item of top) for (const step of item.path) keep.add(step.id);

  const nodes = (ctx.nodes || []).filter((n) => keep.has(n.id));
  if (!nodes.length) return;

  const labelled = new Set([ctx.task.id, ...ctx.task.targets, ...top.map((i) => i.id)]);

  const nodeIds = nodes.map((n) => n.id);
  const idset = new Set(nodeIds);
  const edges = (ctx.edges || []).filter((e) => idset.has(e.source) && idset.has(e.target));
  const depth = bfsDepth(nodeIds, edges, ctx.task.id);

  const rings = new Map();
  for (const n of nodes) {
    const d = depth.has(n.id) ? depth.get(n.id) : 2;
    const key = Math.min(d, 2);
    if (!rings.has(key)) rings.set(key, []);
    rings.get(key).push(n);
  }

  const pos = new Map();
  const order = ["Task", "Service", "Decision", "Incident", "Doc", "Person"];
  const ringGeom = { 1: [88, 84], 2: [136, 142] };
  for (const [d, group] of [...rings.entries()].sort((a, b) => a[0] - b[0])) {
    group.sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind) || a.id.localeCompare(b.id));
    const [rx, ry] = d === 0 ? [0, 0] : ringGeom[d] || ringGeom[2];
    const count = Math.max(group.length, 1);
    group.forEach((n, i) => {
      const a = d === 0 ? 0 : (i / count) * Math.PI * 2 + d * 0.62;
      pos.set(n.id, {
        x: cx + Math.cos(a) * rx,
        y: cy + Math.sin(a) * ry,
        node: n,
        d,
        angle: a,
      });
    });
  }

  for (const [d, [rx, ry]] of Object.entries(ringGeom)) {
    const ring = document.createElementNS("http://www.w3.org/2000/svg", "ellipse");
    ring.setAttribute("cx", cx); ring.setAttribute("cy", cy);
    ring.setAttribute("rx", rx); ring.setAttribute("ry", ry);
    ring.setAttribute("fill", "none"); ring.setAttribute("stroke", "#1a222c");
    ring.setAttribute("stroke-dasharray", "2 6");
    svg.appendChild(ring);
  }

  const gEdges = document.createElementNS("http://www.w3.org/2000/svg", "g");
  svg.appendChild(gEdges);
  for (const e of edges) {
    const a = pos.get(e.source), b = pos.get(e.target);
    if (!a || !b) continue;
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", a.x); line.setAttribute("y1", a.y);
    line.setAttribute("x2", b.x); line.setAttribute("y2", b.y);
    line.setAttribute("class", "edge");
    line.dataset.key = `${e.source}|${e.target}|${e.type}`;
    gEdges.appendChild(line);
  }

  const gNodes = document.createElementNS("http://www.w3.org/2000/svg", "g");
  svg.appendChild(gNodes);
  for (const n of nodes) {
    const p = pos.get(n.id);
    if (!p) continue;
    const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
    g.dataset.id = n.id;

    const halo = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    halo.setAttribute("cx", p.x); halo.setAttribute("cy", p.y);
    halo.setAttribute("r", n.kind === "Task" ? 13 : 9);
    halo.setAttribute("fill", KIND_COLOR[n.kind] || "#888");
    halo.setAttribute("opacity", "0.10");
    g.appendChild(halo);

    const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    const rad = n.kind === "Task" ? 8 : n.kind === "Service" ? 5.6 : 4.6;
    c.setAttribute("cx", p.x); c.setAttribute("cy", p.y); c.setAttribute("r", rad);
    c.setAttribute("fill", KIND_COLOR[n.kind] || "#888");
    c.setAttribute("stroke", "#0b0e12"); c.setAttribute("stroke-width", "1.2");
    g.appendChild(c);

    if (labelled.has(n.id)) {
      const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
      const text = n.label.length > 13 ? n.label.slice(0, 12) + "…" : n.label;
      const half = Math.min(58, text.length * 3.3);
      const lx = Math.max(half + 2, Math.min(W - half - 2, p.x));
      const below = Math.sin(p.angle) >= 0 || p.d === 0;
      label.setAttribute("x", lx);
      label.setAttribute("y", below ? p.y + rad + 12 : p.y - rad - 5);
      label.setAttribute("text-anchor", "middle");
      label.setAttribute("class", "node-label" + (p.d <= 1 ? " strong" : ""));
      label.textContent = text;
      g.appendChild(label);
    }

    g.addEventListener("mouseenter", () => {
      const item = state.ctx.items.find((i) => i.id === n.id);
      if (item) highlight(item);
      showDetailForNode(n);
    });
    g.addEventListener("click", () => {
      const item = state.ctx.items.find((i) => i.id === n.id);
      if (item) select(item);
    });
    gNodes.appendChild(g);
  }

  const legend = $("legend");
  legend.innerHTML = Object.entries(KIND_COLOR)
    .map(([k, c]) => `<span><i style="background:${c}"></i>${k}</span>`)
    .join("");
  $("graphmeta").textContent = `${nodes.length} nodes · ${edges.length} edges`;
}

function itemEdgeKeys(item) {
  const keys = new Set();
  const ids = new Set(item.path.map((s) => s.id));
  for (const step of item.path.slice(1)) {
    const r = step.rel;
    keys.add(`${r.from}|${r.to}|${r.type}`);
  }
  return { keys, ids };
}

function highlight(item) {
  const { keys, ids } = itemEdgeKeys(item);
  document.querySelectorAll("#graph .edge").forEach((line) => {
    const hot = keys.has(line.dataset.key);
    line.classList.toggle("hot", hot);
    line.classList.toggle("dim", !hot);
  });
  document.querySelectorAll("#graph g[data-id]").forEach((g) => {
    g.style.opacity = ids.has(g.dataset.id) ? "1" : "0.28";
  });
}

function clearHighlight() {
  document.querySelectorAll("#graph .edge").forEach((l) => l.classList.remove("hot", "dim"));
  document.querySelectorAll("#graph g[data-id]").forEach((g) => (g.style.opacity = "1"));
}

function select(item) {
  state.selected = item.id;
  let card = null;
  document.querySelectorAll(".item").forEach((el) => {
    const on = el.dataset.id === item.id;
    el.classList.toggle("selected", on);
    if (on) card = el;
  });
  if (card && card.scrollIntoView) card.scrollIntoView({ block: "nearest", behavior: "smooth" });
  highlight(item);
  const chain = [item.path[0].label];
  for (const step of item.path.slice(1)) {
    const r = step.rel;
    chain.push(`${r.arrow === "right" ? "→" : "←"} ${r.type} ${r.arrow === "right" ? "" : "→"} ${step.label}`.replace(/\s+/g, " "));
  }
  const d = $("detail");
  d.innerHTML = `<h4>${esc(item.title)}</h4>
    <div>${esc(item.kind)} · ${esc(item.meta.status || item.meta.severity || "—")} · reach ${item.hops} hop${item.hops > 1 ? "s" : ""} · ${item.tokens} tokens</div>
    <div class="chain">${esc(chain.join("  "))}</div>`;
}

function showDetailForNode(n) {
  const item = state.ctx.items.find((i) => i.id === n.id);
  if (item) return select(item);
  $("detail").innerHTML = `<h4>${esc(n.label)}</h4><div>${esc(n.kind)}${n.status ? " · " + esc(n.status) : ""} — connected, not in the pack</div>`;
}

/* ---------------- keyword comparison ---------------- */

async function openCompare() {
  const kw = await get(`/api/keyword?task=${encodeURIComponent(state.taskId)}&limit=6`);
  $("kwtitle").textContent = kw.query;
  const dead = kw.dead_in_top || 0;
  $("kwlead").textContent = dead
    ? `A keyword search returns ${kw.total_matched} hits and puts ${dead} decision${dead > 1 ? "s" : ""} that ` +
      `${dead > 1 ? "are" : "is"} no longer true in the top results. The graph knows they are dead.`
    : `A keyword search returns ${kw.total_matched} hits by word overlap. It has no idea which of them still describe the system.`;
  const ol = $("kwlist");
  ol.innerHTML = "";
  kw.results.forEach((r, i) => {
    const li = document.createElement("li");
    const bad = r.status === "superseded" || r.status === "deprecated";
    if (bad) li.className = "top";
    li.innerHTML = `
      <span class="rank">${i + 1}</span>
      <span class="kwt">${esc(r.title)}</span>
      <span class="badge">${esc(r.kind.toLowerCase())}</span>
      ${r.status ? `<span class="badge ${esc(r.status)}">${esc(r.status)}</span>` : ""}
      <span class="kwnote">${bad ? "no longer true — still returned" : ""}</span>`;
    ol.appendChild(li);
  });
  $("modal").hidden = false;
}

/* ---------------- wiring ---------------- */

$("closemodal").onclick = () => ($("modal").hidden = true);
$("modal").onclick = (e) => { if (e.target.id === "modal") $("modal").hidden = true; };
$("compare").onclick = openCompare;

let budgetTimer = null;
$("budget").addEventListener("input", (e) => {
  state.budget = Number(e.target.value);
  $("budgetval").textContent = state.budget;
  clearTimeout(budgetTimer);
  budgetTimer = setTimeout(() => loadContext(state.taskId), 160);
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") $("modal").hidden = true;
});

boot().catch((err) => {
  $("empty").style.display = "block";
  $("empty").textContent = "Could not load the store: " + err.message;
});
