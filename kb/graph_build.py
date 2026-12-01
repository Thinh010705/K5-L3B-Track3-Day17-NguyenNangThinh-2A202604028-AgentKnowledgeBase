"""Part 5 — Build a knowledge graph in three layers.

  (a) deterministic  free, exact, from crawl metadata (no LLM):
        Page -IN_SECTION-> Section        Page -NEXT-> Page        Page -LINKS_TO-> Page
        Page -MENTIONS-> Symbol           Symbol -MEMBER_OF-> Object (Chart.load -> Chart)
  (b) llm            ontology-constrained triple extraction, one call per page (strong model):
        only ENTITY_TYPES and RELATIONS below are accepted; every triple must carry an evidence
        quote that really occurs in the page (cheap anti-hallucination check)
  (c) derived        computed from (a)+(b): Entity -MENTIONED_IN-> Page, Page -RELATED-> Page
  (stretch) similar  Entity -SIMILAR_TO-> Entity of the same type that co-occur on the same pages

    python -m kb.graph_build --no-llm      # layer (a) only, instant
    python -m kb.graph_build               # all layers (~110 strong calls, cached)

Outputs: out/graph.json (node-link), out/graph.graphml (Gephi/yEd), out/triples.jsonl.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict

import networkx as nx

from . import config, llm
from .crawl import load_pages

ENTITY_TYPES = ["Feature", "Method", "Option", "Event", "Library", "Mode", "Component", "Value"]
RELATIONS = {
    "REQUIRES": "X needs Y to work (dependency, prerequisite, call order)",
    "CONFIGURED_BY": "X is controlled or enabled by option/method Y",
    "DEFAULT_IS": "the default value or behaviour of X is Y",
    "ALTERNATIVE_TO": "Y can be used instead of X",
    "REPLACED_BY": "X was removed or deprecated and Y replaces it",
    "INCOMPATIBLE_WITH": "X does not work together with Y, or is ignored while Y is active",
    "IGNORES": "X does not take Y into account",
    "PART_OF": "X is a sub-feature or component of Y",
}
TRIPLE_FILE = config.OUT / "triples.jsonl"

EXTRACT_SYSTEM = f"""You extract a knowledge graph from one page of the Graph Nexus JavaScript SDK docs.
Allowed entity types: {", ".join(ENTITY_TYPES)}.
Allowed relations (use ONLY these):
{chr(10).join(f"- {r}: {d}" for r, d in RELATIONS.items())}
Reply with a JSON array and nothing else. Each item:
{{"head": "...", "head_type": "...", "relation": "...", "tail": "...", "tail_type": "...",
  "evidence": "<verbatim quote from the page, at most 25 words>"}}
Rules: at most 12 triples, most important first. Use canonical names: API calls as written in the
docs without parentheses (chart.layout, GraphNexus.mode), options by name (selfLinks), features by
their page name (map mode, 3D view, PDF export). Skip anything not stated on the page."""


# -------------------------------------------------------------------- helpers
def canon(name: str) -> str:
    """Normalise an entity name to a node id: 'Chart.layout()' -> 'chart.layout'."""
    name = re.sub(r"[`'\"]", "", name).strip()
    name = re.sub(r"\(.*?\)$", "", name).strip()
    return re.sub(r"\s+", " ", name).lower()


def evidence_ok(evidence: str, page_text: str, min_overlap: float = 0.7) -> bool:
    """True if the quote really comes from the page: exact substring (whitespace/case-insensitive)
    or at least `min_overlap` of its words appear in the page."""
    norm = lambda s: re.sub(r"\s+", " ", s.lower()).strip()
    ev, page = norm(evidence), norm(page_text)
    if len(ev) < 8:
        return False
    if ev in page:
        return True
    words = re.findall(r"[a-z0-9.]+", ev)
    page_words = set(re.findall(r"[a-z0-9.]+", page))
    return bool(words) and sum(w in page_words for w in words) / len(words) >= min_overlap


# ------------------------------------------------------------------ (a) layer
def deterministic_layer(g: nx.MultiDiGraph, pages: list[dict]) -> None:
    """Add Page, Section, Symbol and Object nodes and the five deterministic edge types.

    Node ids: "page:<slug>", "section:<name>", "sym:<Chart.load>", "obj:<Chart>".
    Node attributes: type (Page/Section/Symbol/Object), label; pages also get title and section.
    Edge attributes: relation, layer="deterministic", source=<page slug or "api">.
    Only add NEXT / LINKS_TO edges to pages that exist in `pages`.
    """
    slugs = {p["slug"] for p in pages}
    for page in pages:
        slug = page["slug"]
        pid = f"page:{slug}"
        section = page["section"]
        g.add_node(pid, type="Page", label=page["title"], title=page["title"], section=section)
        sid = f"section:{section}"
        g.add_node(sid, type="Section", label=section)
        g.add_edge(pid, sid, relation="IN_SECTION", layer="deterministic", source=slug)
        if page.get("next") in slugs:
            g.add_edge(pid, f"page:{page['next']}", relation="NEXT", layer="deterministic", source=slug)
        for linked in sorted(set(page.get("links", [])) & slugs):
            g.add_edge(pid, f"page:{linked}", relation="LINKS_TO", layer="deterministic", source=slug)
        for symbol in sorted(set(page.get("symbols", []))):
            sym = f"sym:{symbol}"
            g.add_node(sym, type="Symbol", label=symbol)
            g.add_edge(pid, sym, relation="MENTIONS", layer="deterministic", source=slug)
            if "." in symbol:
                owner = symbol.split(".")[0]
                oid = f"obj:{owner}"
                g.add_node(oid, type="Object", label=owner)
                if not any(d.get("relation") == "MEMBER_OF" for d in g.get_edge_data(sym, oid, default={}).values()):
                    g.add_edge(sym, oid, relation="MEMBER_OF", layer="deterministic", source="api")


# ------------------------------------------------------------------ (b) layer
def extract_triples(page: dict) -> list[dict]:
    """Call the strong model with EXTRACT_SYSTEM on one page and return only VALID triples:
    relation in RELATIONS, both entity types in ENTITY_TYPES, non-empty head/tail,
    evidence_ok(...) True. Add "source": page slug to every triple."""
    prompt = f"Title: {page['title']}\nSlug: {page['slug']}\nMarkdown:\n{page['markdown'][:12000]}"
    raw = llm.chat(prompt, system=EXTRACT_SYSTEM, tier="strong", max_tokens=1600)
    value = llm.parse_json(raw, default=[])
    if not isinstance(value, list):
        return []
    accepted = []
    for item in value:
        if (not isinstance(item, dict) or item.get("relation") not in RELATIONS or
                item.get("head_type") not in ENTITY_TYPES or item.get("tail_type") not in ENTITY_TYPES):
            continue
        head, tail, evidence = (str(item.get(key) or "").strip() for key in ("head", "tail", "evidence"))
        if not head or not tail or not evidence_ok(evidence, page["markdown"]):
            continue
        accepted.append({"head": head, "tail": tail, "relation": item["relation"],
                         "head_type": item["head_type"], "tail_type": item["tail_type"],
                         "evidence": evidence, "source": page["slug"]})
    return accepted


def llm_layer(g: nx.MultiDiGraph, pages: list[dict]) -> list[dict]:
    cached: dict[str, list] = {}
    if TRIPLE_FILE.exists():
        for line in TRIPLE_FILE.read_text().splitlines():
            row = json.loads(line)
            cached.setdefault(row["source"], []).append(row)
        done = set(json.loads((config.OUT / "triples_done.json").read_text())) \
            if (config.OUT / "triples_done.json").exists() else set(cached)
    else:
        done = set()
    todo = [p for p in pages if p["slug"] not in done]
    if todo:
        print(f"  extracting triples from {len(todo)} pages with {config.WORKERS} workers ...")
        with TRIPLE_FILE.open("a") as f:
            for page, triples in zip(todo, llm.imap(extract_triples, todo)):
                cached[page["slug"]] = triples
                done.add(page["slug"])
                for t in triples:
                    f.write(json.dumps(t, ensure_ascii=False) + "\n")
        (config.OUT / "triples_done.json").write_text(json.dumps(sorted(done)))
    symbols = {canon(d["label"]): n for n, d in g.nodes(data=True) if d.get("type") == "Symbol"}
    triples = [t for p in pages for t in cached.get(p["slug"], [])]
    for t in triples:
        ids = []
        for name, typ in ((t["head"], t["head_type"]), (t["tail"], t["tail_type"])):
            key = canon(name)
            node = symbols.get(key) or f"ent:{key}"     # reuse the API symbol node when names match
            if node not in g:
                g.add_node(node, type=typ, label=name)
            ids.append(node)
        g.add_edge(ids[0], ids[1], relation=t["relation"], layer="llm", source=t["source"], evidence=t["evidence"])
    return triples


# ------------------------------------------------------------------ (c) layer
def derived_layer(g: nx.MultiDiGraph, min_shared: int = 2) -> None:
    """Add computed edges:
      * Entity -MENTIONED_IN-> Page for every llm-layer edge (both endpoints -> page:<source>),
        once per (entity, page) pair.
      * Page -RELATED-> Page (both directions) when two pages share >= min_shared Symbol/Entity
        neighbours; attribute weight = number shared.
    Use layer="derived".
    """
    mentioned: set[tuple[str, str]] = set()
    for u, v, d in list(g.edges(data=True)):
        if d.get("layer") != "llm":
            continue
        page = f"page:{d['source']}"
        if page not in g:
            continue
        for entity in (u, v):
            if (entity, page) not in mentioned:
                g.add_edge(entity, page, relation="MENTIONED_IN", layer="derived", source=d["source"])
                mentioned.add((entity, page))
    concepts: dict[str, set[str]] = defaultdict(set)
    for u, v, d in g.edges(data=True):
        if d.get("relation") == "MENTIONS":
            concepts[u].add(v)
        elif d.get("relation") == "MENTIONED_IN":
            concepts[v].add(u)
    page_ids = sorted(n for n, d in g.nodes(data=True) if d.get("type") == "Page")
    for i, a in enumerate(page_ids):
        for b in page_ids[i + 1:]:
            shared = len(concepts[a] & concepts[b])
            if shared >= min_shared:
                for u, v in ((a, b), (b, a)):
                    g.add_edge(u, v, relation="RELATED", layer="derived", weight=shared, source="derived")


# --------------------------------------------------------- stretch: similar layer
def similar_name_compatible(a: str, b: str) -> bool:
    """Conservative API-name filter for Jaccard candidates, without another model call.

    Match the same method on different objects, related coordinate methods on the
    same object, or corresponding named types (such as ChartEvents/TimeBarEvents).
    This deliberately favors precision over the number of retained edges.
    """
    if not (a.startswith("sym:") and b.startswith("sym:")):
        return False
    left, right = a[4:], b[4:]
    if ("." in left) != ("." in right):
        return False

    def words(name: str) -> list[str]:
        return [word.lower() for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", name)]

    if "." in left:
        owner_a, method_a = left.split(".", 1)
        owner_b, method_b = right.split(".", 1)
        if method_a.casefold() == method_b.casefold():
            return True
        parts_a, parts_b = words(method_a), words(method_b)
        return (owner_a == owner_b and len(parts_a) > 1 and len(parts_b) > 1
                and parts_a[-1] == parts_b[-1])
    parts_a, parts_b = words(left), words(right)
    return len(parts_a) > 1 and len(parts_b) > 1 and parts_a[-1] == parts_b[-1]


def similar_layer(g: nx.MultiDiGraph, min_jaccard: float = 0.5, min_pages: int = 3,
                  name_filter: bool = False) -> int:
    """Stretch goal (not graded by tests): Entity -SIMILAR_TO-> Entity, both directions.

    Two Symbol/Entity nodes of the SAME type are candidates when they appear on overlapping sets
    of pages: Jaccard(pages(a), pages(b)) >= min_jaccard, and each appears on >= min_pages pages.
    name_filter=True additionally requires compatible API names; the raw Jaccard mode remains
    available for comparison with the assignment's original definition.
    pages(x) = sources of MENTIONS edges into x  ∪  targets of MENTIONED_IN edges out of x.
    Edge attributes: relation="SIMILAR_TO", layer="similar", weight=round(jaccard, 2), source="similar".
    Returns the number of similar pairs (each pair adds two edges).
    Only runs with `python -m kb.graph_build --similar`, so the default graph stays unchanged.
    """
    pages_by_concept: dict[str, set[str]] = defaultdict(set)
    for u, v, d in g.edges(data=True):
        if d.get("relation") == "MENTIONS" and u.startswith("page:"):
            pages_by_concept[v].add(u)
        elif d.get("relation") == "MENTIONED_IN" and v.startswith("page:"):
            pages_by_concept[u].add(v)

    by_type: dict[str, list[str]] = defaultdict(list)
    for node, pages in pages_by_concept.items():
        if (len(pages) >= min_pages and
                (node.startswith("sym:") or node.startswith("ent:"))):
            by_type[g.nodes[node]["type"]].append(node)

    pairs = 0
    for nodes in by_type.values():
        ordered = sorted(nodes)
        for i, a in enumerate(ordered):
            a_pages = pages_by_concept[a]
            for b in ordered[i + 1:]:
                b_pages = pages_by_concept[b]
                shared = len(a_pages & b_pages)
                if shared / len(a_pages | b_pages) < min_jaccard:
                    continue
                if name_filter and not similar_name_compatible(a, b):
                    continue
                if any(d.get("relation") == "SIMILAR_TO"
                       for d in g.get_edge_data(a, b, default={}).values()):
                    continue
                weight = round(shared / len(a_pages | b_pages), 2)
                for u, v in ((a, b), (b, a)):
                    g.add_edge(u, v, relation="SIMILAR_TO", layer="similar",
                               weight=weight, source="similar")
                pairs += 1
    return pairs


# ------------------------------------------------------------------- build
def build(use_llm: bool = True, limit: int | None = None,
          similar: bool = False, similar_filtered: bool = False) -> tuple[nx.MultiDiGraph, dict]:
    pages = load_pages()[:limit] if limit else load_pages()
    g = nx.MultiDiGraph()
    llm.reset_usage()
    deterministic_layer(g, pages)
    if use_llm:
        llm_layer(g, pages)
    derived_layer(g)
    if similar or similar_filtered:
        similar_layer(g, name_filter=similar_filtered)
    u = llm.reset_usage()
    save(g)
    stats = {"nodes": g.number_of_nodes(), "edges": g.number_of_edges(),
             "node_types": dict(Counter(d.get("type") for _, d in g.nodes(data=True)).most_common()),
             "relations": dict(Counter(d["relation"] for *_, d in g.edges(data=True)).most_common()),
             "calls": u.calls, "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
             "llm_seconds": round(u.seconds, 1), "cost_usd": round(u.cost_usd(), 4)}
    if use_llm and not limit:
        from .compile_wiki import _save_index_cost
        if not u.calls:                     # every triple came from out/triples.jsonl: keep the cost that
            prev = _load_index_costs().get("graph", {})          # was paid when they were extracted
            stats.update({k: prev[k] for k in ("calls", "input_tokens", "output_tokens", "llm_seconds", "cost_usd")
                          if k in prev})
        _save_index_cost("graph", stats)
    if limit:
        print(f"  WARNING: out/graph.json now holds only {len(pages)} pages (smoke test, cost not recorded). "
              "Run `python -m kb.graph_build` without --limit before graph_rag or the benchmark.")
    return g, stats


def _load_index_costs() -> dict:
    path = config.OUT / "index_costs.json"
    return json.loads(path.read_text()) if path.exists() else {}


# node-link JSON names the edge endpoints "source"/"target" by default, which would overwrite the
# edge attribute source=<page slug> on save and drop it on load. Store the endpoints under other keys.
_ENDPOINTS = {"source": "from", "target": "to"}


def save(g: nx.MultiDiGraph) -> None:
    data = nx.node_link_data(g, edges="edges", **_ENDPOINTS)
    (config.OUT / "graph.json").write_text(json.dumps(data, ensure_ascii=False))
    flat = nx.MultiDiGraph()
    for n, d in g.nodes(data=True):
        flat.add_node(n, **{k: str(v) for k, v in d.items()})
    for u, v, d in g.edges(data=True):
        flat.add_edge(u, v, **{k: str(v_) for k, v_ in d.items()})
    nx.write_graphml(flat, config.OUT / "graph.graphml")


def load() -> nx.MultiDiGraph:
    path = config.OUT / "graph.json"
    if not path.exists():
        raise SystemExit("out/graph.json missing: run `python -m kb.graph_build` first")
    data = json.loads(path.read_text())
    if data["edges"] and "from" not in data["edges"][0]:
        raise SystemExit("out/graph.json uses the old format, which lost each edge's source page: rerun "
                         "`python -m kb.graph_build` (extracted triples are cached, so no new LLM calls)")
    return nx.node_link_graph(data, directed=True, multigraph=True, edges="edges", **_ENDPOINTS)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-llm", action="store_true", help="deterministic + derived layers only")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--similar", action="store_true", help="stretch: add SIMILAR_TO edges")
    ap.add_argument("--similar-filtered", action="store_true",
                    help="stretch: add SIMILAR_TO edges after a conservative API-name filter")
    args = ap.parse_args()
    _, stats = build(use_llm=not args.no_llm, limit=args.limit, similar=args.similar,
                     similar_filtered=args.similar_filtered)
    print(json.dumps(stats, indent=2))
