"""Offline evaluation of the four feed strategies on our own database: a time-split replay.

Usage (from the instakill folder, after seeding):
    .venv/bin/python scripts/evaluate.py [--db instakill.db] [--cutoff ISO-date] [--seed 42] [--out reports/]

Protocol (details in docs/evaluation-protocol.md):
- cut-off T: by default the moment by which 80 % of the likes had happened;
- snapshot: a temporary copy of the database without any like, post, follow or user from T on;
- users: at least MIN_LIKES_BEFORE likes before T and at least one like after T on a snapshot post;
- one question per user and strategy: the top 10 of the same service function GET /feed calls
  (app.services.feed_service.get_feed), on the snapshot, with now = T; `popularity` is a scorer
  that exists only in this script (it is not a strategy of the API);
- relevance: the snapshot posts the user liked at or after T; metric: NDCG@10;
- uncertainty: 95 % paired bootstrap over users, with a fixed seed.

Writes reports/eval_results.csv, reports/baseline_table.md (both deterministic) and reports/dashboard.html.
Needs the optional extra `eval` (matplotlib): pip install -e ".[eval]".
"""
import argparse
import base64
import csv
import hashlib
import html
import io
import math
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:  # so that `python scripts/evaluate.py` finds the app package
    sys.path.insert(0, str(ROOT))

from app.db import database, feed_repository, post_repository  # noqa: E402
from app.feed.learned import load_model  # noqa: E402
from app.services import feed_service  # noqa: E402

K = 10
CUTOFF_QUANTILE = 0.80
MIN_LIKES_BEFORE = 3
POPULARITY_DAYS = 365          # the popularity scorer counts the likes of the last year, like the lab
N_BOOT = 2000
MIN_SLICE_USERS = 5            # below this, a slice's interval says nothing: its verdict is always "unclear"
SYSTEMS = ("chronological", "popularity", "for_you", "learned")
BASELINES = ("chronological", "popularity", "for_you")
GROUPS = ("new (<10 likes)", "casual (10-49)", "regular (50-199)", "power (200+)")
COLORS = {"chronological": "#9AA6BD", "popularity": "#F7A30F", "for_you": "#10ADB6", "learned": "#0B2F63"}
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"  # how SQLite stores created_at (UTC, no timezone)
TABLES = ("user", "post", "follow", '"like"')


# ---------------------------------------------------------------- metric and statistics (pure)

def ndcg_at_k(ranked_ids, relevant, k=K):
    """NDCG@k with several relevant items: DCG = sum rel_i / log2(i + 2), divided by the DCG of a perfect top k."""
    if not relevant:
        return 0.0
    dcg = sum(1.0 / math.log2(i + 2) for i, post_id in enumerate(list(ranked_ids)[:k]) if post_id in relevant)
    ideal = sum(1.0 / math.log2(i + 2) for i in range(min(len(relevant), k)))
    return dcg / ideal


def user_group(likes_before):
    if likes_before < 10:
        return GROUPS[0]
    if likes_before < 50:
        return GROUPS[1]
    if likes_before < 200:
        return GROUPS[2]
    return GROUPS[3]


def bootstrap_mean(values, seed, n_boot=N_BOOT):
    """Mean of `values` (one per user) and its 95 % bootstrap interval, resampling users."""
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    means = values[rng.integers(0, len(values), size=(n_boot, len(values)))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return {"mean": float(values.mean()), "low": float(low), "high": float(high)}


def paired_bootstrap(a, b, seed, n_boot=N_BOOT):
    """mean(a - b) and its 95 % interval; the same resampled user is used for a and b."""
    r = bootstrap_mean(np.asarray(a, dtype=float) - np.asarray(b, dtype=float), seed, n_boot)
    return {"diff": r["mean"], "low": r["low"], "high": r["high"]}


def verdict(r):
    return "wins" if r["low"] > 0 else "loses" if r["high"] < 0 else "unclear"


# ---------------------------------------------------------------- data

def to_sql_time(moment):
    """A datetime -> the naive UTC text SQLite stores."""
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    return moment.strftime(TIME_FORMAT)


def read_likes(db_path):
    """Every like as (user_id, post_id, created_at text), oldest first."""
    with sqlite3.connect(db_path) as conn:
        return conn.execute(
            'SELECT user_id, post_id, created_at FROM "like" ORDER BY created_at, user_id, post_id'
        ).fetchall()


def default_cutoff(likes):
    """The moment by which 80 % of the likes had happened: the time of like number floor(0.8 n)."""
    if not likes:
        raise SystemExit("the database has no likes: seed it first")
    return likes[int(CUTOFF_QUANTILE * len(likes))][2]


def database_fingerprint(db_path):
    """SHA-256 of the rows of the four tables in a fixed order (independent of the SQLite file layout)."""
    digest = hashlib.sha256()
    with sqlite3.connect(db_path) as conn:
        for table in TABLES:
            for row in conn.execute(f"SELECT * FROM {table} ORDER BY 1, 2, 3"):
                digest.update(repr(tuple(row)).encode("utf-8"))
                digest.update(b"\n")
    return digest.hexdigest()


def code_commit():
    """The last commit that changed the evaluated code (app/, scripts/, models/), '+dirty' if it has local changes."""
    try:
        paths = ["app", "scripts", "models", "pyproject.toml"]
        commit = subprocess.run(["git", "log", "-1", "--format=%h", "--", *paths], cwd=ROOT,
                                capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", *paths], cwd=ROOT,
                               capture_output=True, text=True, check=True).stdout.strip()
        return (commit or "none") + ("+dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def make_snapshot(db_path, cutoff, snapshot_path):
    """Copy the database and delete everything that did not exist before `cutoff` (text, naive UTC)."""
    shutil.copyfile(db_path, snapshot_path)
    with sqlite3.connect(snapshot_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute('DELETE FROM "like" WHERE created_at >= ?', (cutoff,))
        conn.execute("DELETE FROM follow WHERE created_at >= ?", (cutoff,))
        conn.execute("DELETE FROM post WHERE created_at >= ?", (cutoff,))
        conn.execute("DELETE FROM user WHERE created_at >= ?", (cutoff,))


# ---------------------------------------------------------------- the replay

def popularity_top_k(user_id, now_text, k=K):
    """Baseline that exists only here: the candidates of GET /feed by likes of the last year, ties by post id."""
    liked = feed_repository.list_liked_post_ids(user_id)
    candidates = [p.id for p in post_repository.list_posts() if p.user_id != user_id and p.id not in liked]
    since = to_sql_time(datetime.strptime(now_text, TIME_FORMAT) - timedelta(days=POPULARITY_DAYS))
    counts = {}
    for _, post_id, created_at in feed_repository.list_likes():
        if since <= created_at < now_text:
            counts[post_id] = counts.get(post_id, 0) + 1
    return sorted(candidates, key=lambda post_id: (-counts.get(post_id, 0), post_id))[:k]


def evaluate(db_path, cutoff, seed):
    """Run the protocol. Returns (rows, meta): one row per user and strategy, and the run metadata."""
    likes = read_likes(db_path)
    model = load_model()
    if model is None:
        raise SystemExit("models/like_model.npz is missing: strategy=learned cannot be evaluated")

    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / "snapshot.db"
        make_snapshot(db_path, cutoff, snapshot)
        with sqlite3.connect(snapshot) as conn:
            snapshot_posts = {row[0] for row in conn.execute("SELECT id FROM post")}

        likes_before, relevant = {}, {}
        for user, post, created_at in likes:
            if created_at < cutoff:
                likes_before[user] = likes_before.get(user, 0) + 1
            elif post in snapshot_posts:
                relevant.setdefault(user, set()).add(post)
        users = sorted(u for u in relevant if likes_before.get(u, 0) >= MIN_LIKES_BEFORE)

        now = datetime.strptime(cutoff, TIME_FORMAT)
        previous = database.DB_PATH
        database.DB_PATH = snapshot          # every repository call now reads the snapshot
        try:
            rows = []
            for user in users:
                for strategy in SYSTEMS:
                    if strategy == "popularity":
                        ranked = popularity_top_k(user, cutoff)
                    else:
                        items = feed_service.get_feed(user, K, strategy, now, model)
                        ranked = [item.post.id for item in items]
                    rows.append({"user_id": user, "strategy": strategy,
                                 "ndcg_at_10": ndcg_at_k(ranked, relevant[user]),
                                 "n_relevant": len(relevant[user]),
                                 "user_group": user_group(likes_before[user])})
        finally:
            database.DB_PATH = previous

    meta = {"cutoff": cutoff, "seed": seed, "users": len(users), "likes": len(likes),
            "likes_before": sum(1 for like in likes if like[2] < cutoff),
            "fingerprint": database_fingerprint(db_path), "commit": code_commit()}
    return rows, meta


# ---------------------------------------------------------------- summaries

def per_user(rows, users=None):
    """strategy -> NDCG array, users in the same order for every strategy."""
    table = {}
    for r in rows:
        if users is None or r["user_id"] in users:
            table.setdefault(r["strategy"], []).append(r["ndcg_at_10"])
    return {s: np.array(table.get(s, [])) for s in SYSTEMS}


def summarize(rows, seed):
    """The numbers of the baseline table: each strategy's mean and interval, and learned minus the best baseline."""
    overall = per_user(rows)
    strategies = {s: bootstrap_mean(overall[s], seed) for s in SYSTEMS}
    group_of = {r["user_id"]: r["user_group"] for r in rows}
    slices = [("all users", set(group_of))] + [(g, {u for u, x in group_of.items() if x == g}) for g in GROUPS]
    lifts = []
    for name, users in slices:
        scores = per_user(rows, users)
        n = len(scores["learned"])
        if n == 0:
            lifts.append({"slice": name, "n": 0})
            continue
        best = max(BASELINES, key=lambda s: (scores[s].mean(), -BASELINES.index(s)))
        r = paired_bootstrap(scores["learned"], scores[best], seed)
        by_strategy = {s: bootstrap_mean(scores[s], seed) for s in SYSTEMS}
        decided = verdict(r) if n >= MIN_SLICE_USERS else f"unclear (fewer than {MIN_SLICE_USERS} users)"
        lifts.append({"slice": name, "n": n, "best": best, "learned": scores["learned"].mean(),
                      "baseline": scores[best].mean(), **r, "verdict": decided, "by_strategy": by_strategy})
    return strategies, lifts


# ---------------------------------------------------------------- reports

def write_results(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["user_id", "strategy", "ndcg_at_10", "n_relevant", "user_group"])
        for r in rows:
            writer.writerow([r["user_id"], r["strategy"], f"{r['ndcg_at_10']:.6f}", r["n_relevant"], r["user_group"]])


def interval(r, signed=False):
    fmt = "{:+.3f}" if signed else "{:.3f}"
    return f"[{fmt.format(r['low'])}, {fmt.format(r['high'])}]"


def baseline_markdown(strategies, lifts, meta):
    lines = ["# Baseline table: offline evaluation of the feed strategies", "",
             "Generated by `scripts/evaluate.py`. NDCG@10 per user on a time-split replay of the database; "
             "95 % intervals from a paired bootstrap over users. Protocol: `docs/evaluation-protocol.md`.", "",
             "## Run metadata", "", "| | |", "|---|---|",
             f"| cut-off T (UTC) | {meta['cutoff']} |",
             f"| seed | {meta['seed']} |",
             f"| bootstrap resamples | {N_BOOT} |",
             f"| users evaluated | {meta['users']} |",
             f"| likes in the database / before T | {meta['likes']} / {meta['likes_before']} |",
             f"| database fingerprint (SHA-256 of the rows) | `{meta['fingerprint']}` |",
             f"| code commit (app/, scripts/, models/) | `{meta['commit']}` |", "",
             "## The four strategies", "",
             "| strategy | mean NDCG@10 | 95 % interval | users |", "|---|---:|---:|---:|"]
    for s in SYSTEMS:
        r = strategies[s]
        lines.append(f"| {s} | {r['mean']:.3f} | {interval(r)} | {meta['users']} |")
    lines += ["", "## `learned` minus the best baseline", "",
              "The best baseline is the one of `chronological`, `popularity`, `for_you` with the highest mean in that slice. "
              "Verdict: `wins` if the interval is above 0, `loses` if below 0, `unclear` if it contains 0 "
              f"or if the slice has fewer than {MIN_SLICE_USERS} users.", "",
              "| slice | users | best baseline | learned | baseline | difference | 95 % interval | verdict |",
              "|---|---:|---|---:|---:|---:|---:|---|"]
    for r in lifts:
        if r["n"] == 0:
            lines.append(f"| {r['slice']} | 0 | – | – | – | – | – | no users |")
        else:
            lines.append(f"| {r['slice']} | {r['n']} | {r['best']} | {r['learned']:.3f} | {r['baseline']:.3f} | "
                         f"{r['diff']:+.3f} | {interval(r, signed=True)} | {r['verdict']} |")
    return "\n".join(lines) + "\n"


def figure_to_base64(fig):
    import matplotlib.pyplot as plt
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=110, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def draw_charts(strategies, lifts):
    """Three charts, each titled with its question. Returns a list of (question, base64 PNG)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm

    charts = []

    # 1. the four strategies with their intervals (points, x axis from 0)
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for i, s in enumerate(SYSTEMS):
        r = strategies[s]
        ax.errorbar(r["mean"], i, xerr=[[r["mean"] - r["low"]], [r["high"] - r["mean"]]],
                    fmt="o", color=COLORS[s], capsize=5, ms=9)
    ax.set_yticks(range(len(SYSTEMS)), SYSTEMS)
    ax.set_xlim(0, max(0.1, max(r["high"] for r in strategies.values()) * 1.2))
    ax.set_xlabel("mean NDCG@10 over users (95 % bootstrap interval)")
    ax.set_ylabel("strategy")
    question = "Which feed strategy puts the posts users will like in their top 10, and how sure are we?"
    ax.set_title(question, fontsize=10)
    charts.append((question, figure_to_base64(fig)))

    # 2. learned minus the best baseline per slice, coloured on a diverging scale centred on 0
    shown = [r for r in lifts if r["n"] > 0]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    m = max(0.05, *(max(abs(r["low"]), abs(r["high"])) for r in shown)) * 1.15
    norm = TwoSlopeNorm(vmin=-m, vcenter=0.0, vmax=m)
    cmap = plt.get_cmap("RdBu")
    for i, r in enumerate(shown):
        ax.errorbar(r["diff"], i, xerr=[[r["diff"] - r["low"]], [r["high"] - r["diff"]]],
                    fmt="o", color=cmap(norm(r["diff"])), mec="black", ecolor="dimgray", capsize=5, ms=9)
    ax.axvline(0, color="black", lw=1)
    ax.set_xlim(-m, m)
    ax.set_yticks(range(len(shown)), [f"{r['slice']} vs {r['best']} (n={r['n']})" for r in shown])
    ax.invert_yaxis()
    ax.set_xlabel("NDCG@10: learned minus the best baseline of the slice (left of 0 = learned loses)")
    ax.set_ylabel("slice of users")
    fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, label="difference")
    question = "Where does learned beat or lose to the best simple feed?"
    ax.set_title(question, fontsize=10)
    charts.append((question, figure_to_base64(fig)))

    # 3. every strategy per user group, with intervals
    fig, ax = plt.subplots(figsize=(8, 4))
    groups = [r for r in lifts[1:] if r["n"] > 0]
    width = 0.18
    for j, s in enumerate(SYSTEMS):
        xs = [i + (j - 1.5) * width for i in range(len(groups))]
        means = [g["by_strategy"][s]["mean"] for g in groups]
        errs = [[g["by_strategy"][s]["mean"] - g["by_strategy"][s]["low"] for g in groups],
                [g["by_strategy"][s]["high"] - g["by_strategy"][s]["mean"] for g in groups]]
        ax.errorbar(xs, means, yerr=errs, fmt="o", color=COLORS[s], capsize=3, label=s)
    ax.set_xticks(range(len(groups)), [f"{g['slice']}\nn={g['n']}" for g in groups])
    ax.set_ylim(0, None)
    ax.set_xlabel("user group (likes before the cut-off)")
    ax.set_ylabel("mean NDCG@10 (95 % interval)")
    ax.legend(fontsize=8)
    question = "Does the ranking of the strategies change with how much we know about the user?"
    ax.set_title(question, fontsize=10)
    charts.append((question, figure_to_base64(fig)))
    return charts


def markdown_to_html(lines):
    """baseline_table.md -> HTML (headings, paragraphs and pipe tables; a small parser, no dependency)."""
    out, table = [], []

    def clean(text):
        return html.escape(text.strip()).replace("`", "")

    def flush():
        if table:
            header, *body = [[clean(c) for c in row.strip().strip("|").split("|")] for row in table]
            out.append("<table><tr>" + "".join(f"<th>{c}</th>" for c in header) + "</tr>"
                       + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in body)
                       + "</table>")
            table.clear()

    for line in lines:
        if line.startswith("|"):
            if not set(line) <= set("|-: "):
                table.append(line)
            continue
        flush()
        if line.startswith("# "):
            out.append(f"<h1>{clean(line[2:])}</h1>")
        elif line.startswith("## "):
            out.append(f"<h2>{clean(line[3:])}</h2>")
        elif line.strip():
            out.append(f"<p>{clean(line)}</p>")
    flush()
    return "\n".join(out)


def write_dashboard(markdown, charts, path):
    figures = "\n".join(f'<figure><img alt="{html.escape(q)}" src="data:image/png;base64,{b64}"></figure>'
                        for q, b64 in charts)
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>InstaKill: offline evaluation of the feed</title>
<style>
body {{ font-family: -apple-system, Helvetica, Arial, sans-serif; max-width: 980px; margin: 2rem auto; padding: 0 1rem; color: #1b1b1b; }}
table {{ border-collapse: collapse; margin: 0.5rem 0 1.5rem; font-size: 0.9rem; }}
th, td {{ border: 1px solid #ccc; padding: 0.3rem 0.6rem; text-align: left; }}
th {{ background: #f2f2f2; }}
figure {{ margin: 1.5rem 0; }}
img {{ max-width: 100%; }}
</style>
</head>
<body>
{markdown_to_html(markdown.splitlines())}
<h2>Charts</h2>
{figures}
</body>
</html>
"""
    path.write_text(page, encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline evaluation of the feed strategies (time-split replay).")
    parser.add_argument("--db", type=Path, default=ROOT / "instakill.db")
    parser.add_argument("--cutoff", help="ISO date or time (UTC); default: the moment of 80 %% of the likes")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=ROOT / "reports")
    args = parser.parse_args(argv)
    if not args.db.exists():
        raise SystemExit(f"{args.db} not found: seed the database first")

    cutoff = to_sql_time(datetime.fromisoformat(args.cutoff)) if args.cutoff else default_cutoff(read_likes(args.db))
    rows, meta = evaluate(args.db, cutoff, args.seed)
    if not rows:
        raise SystemExit("no user has enough likes before and after the cut-off")
    strategies, lifts = summarize(rows, args.seed)

    args.out.mkdir(parents=True, exist_ok=True)
    write_results(rows, args.out / "eval_results.csv")
    markdown = baseline_markdown(strategies, lifts, meta)
    (args.out / "baseline_table.md").write_text(markdown, encoding="utf-8")
    write_dashboard(markdown, draw_charts(strategies, lifts), args.out / "dashboard.html")
    print(markdown)
    print(f"wrote {args.out / 'eval_results.csv'}, {args.out / 'baseline_table.md'}, {args.out / 'dashboard.html'}")


if __name__ == "__main__":
    main()
