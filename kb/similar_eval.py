"""Compare page co-occurrence SIMILAR_TO edges with description embeddings.

    python -m kb.graph_build --similar
    python -m kb.similar_eval --model text-embedding-3-small

Writes candidate pairs and reproducible 20-pair samples to out/similar_eval.json.
The samples still need human labels: related API names are not necessarily similar.
"""
from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict

from . import config
from .crawl import load_pages
from .graph_build import load
from .retriever import _embed


def page_sets(g) -> dict[str, set[str]]:
    found: dict[str, set[str]] = defaultdict(set)
    for u, v, data in g.edges(data=True):
        if data.get("relation") == "MENTIONS" and u.startswith("page:"):
            found[v].add(u[5:])
        elif data.get("relation") == "MENTIONED_IN" and v.startswith("page:"):
            found[u].add(v[5:])
    return found


def description(g, node: str, slugs: set[str], pages: dict[str, dict]) -> str:
    label = g.nodes[node].get("label", node)
    evidence = list(dict.fromkeys(
        data.get("evidence", "") for _, _, data in
        list(g.in_edges(node, data=True)) + list(g.out_edges(node, data=True))
        if data.get("layer") == "llm" and data.get("evidence")))
    excerpts = []
    for slug in sorted(slugs):
        page = pages.get(slug)
        if not page:
            continue
        for line in page["markdown"].splitlines():
            if label.lower() in line.lower() and len(line.strip()) > len(label) + 8:
                excerpts.append(f"{page['title']}: {line.strip()[:220]}")
                break
        if len(excerpts) >= 3:
            break
    details = evidence[:3] or excerpts[:3]
    if not details:
        details = [pages[s]["title"] for s in sorted(slugs)[:3] if s in pages]
    return f"{g.nodes[node]['type']} {label}. " + " ".join(details)


def evaluate(model: str, threshold: float = 0.8, sample: int = 20) -> dict:
    g = load()
    page_index = {p["slug"]: p for p in load_pages()}
    sets = page_sets(g)
    nodes = sorted(n for n, slugs in sets.items()
                   if len(slugs) >= 3 and n.startswith(("sym:", "ent:")))
    descriptions = [description(g, n, sets[n], page_index) for n in nodes]
    config.EMBED_MODEL = model
    vectors = _embed(descriptions)
    by_type: dict[str, list[int]] = defaultdict(list)
    for i, node in enumerate(nodes):
        by_type[g.nodes[node]["type"]].append(i)

    cosine = []
    for indices in by_type.values():
        for pos, i in enumerate(indices):
            for j in indices[pos + 1:]:
                score = float(vectors[i] @ vectors[j])
                if score >= threshold:
                    cosine.append({"a": nodes[i], "b": nodes[j], "score": round(score, 3)})
    cooccur = [{"a": u, "b": v, "score": data["weight"]}
               for u, v, data in g.edges(data=True)
               if data.get("relation") == "SIMILAR_TO" and u < v]
    cosine.sort(key=lambda x: (-x["score"], x["a"], x["b"]))
    cooccur.sort(key=lambda x: (x["a"], x["b"]))
    rng = random.Random(17)
    result = {"model": model, "cosine_threshold": threshold,
              "eligible_nodes": len(nodes), "cooccur_pairs": len(cooccur),
              "cosine_pairs": len(cosine),
              "overlap_pairs": len({(x["a"], x["b"]) for x in cooccur} &
                                   {(x["a"], x["b"]) for x in cosine}),
              "cooccur_sample": rng.sample(cooccur, min(sample, len(cooccur))),
              "cosine_sample": rng.sample(cosine, min(sample, len(cosine))),
              "cosine_top": cosine[:20]}
    (config.OUT / "similar_eval.json").write_text(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=config.EMBED_MODEL or "text-embedding-3-small")
    ap.add_argument("--threshold", type=float, default=0.8)
    args = ap.parse_args()
    result = evaluate(args.model, args.threshold)
    print(json.dumps({k: v for k, v in result.items() if not isinstance(v, list)}, indent=2))
    print(f"Samples written to {config.OUT / 'similar_eval.json'}")
