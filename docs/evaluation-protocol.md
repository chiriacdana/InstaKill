# Evaluation protocol: the feed strategies, offline (Week 7)

How to run it (after seeding the database with `scripts/seed_movielens.py`):

```bash
pip install -e ".[eval]"        # matplotlib, only for the evaluation
python scripts/evaluate.py      # --db instakill.db --cutoff <ISO date> --seed 42 --out reports/
```

It writes `reports/eval_results.csv`, `reports/baseline_table.md` and `reports/dashboard.html`. The same database and arguments give byte-identical `eval_results.csv` and `baseline_table.md`. The numbers quoted below are from the committed run.

## Question

On our own data, which feed strategy puts the posts a user is going to like into their top 10, by how much, for which users, and how sure are we? We compare four systems: `chronological`, `for_you` and `learned` (the three strategies of `GET /feed`) and `popularity`, a baseline that exists only inside the evaluation script (the candidates of `GET /feed` sorted by their likes in the last 365 days, ties by post id). It is not added to the API.

## Cut-off and snapshot

The cut-off `T` is the moment by which 80 % of the likes had happened: the time of like number `floor(0.8 n)` in time order. With the seeded database that is **2015-11-22 10:46:11 UTC** (24 547 of 30 684 likes are before it). The script copies the database to a temporary file and deletes from the copy every like, follow, post and user whose `created_at` is at or after `T`. Our follows come from likes (A follows B at the time of A's 3rd like of B's posts), so a follow that exists before `T` was created by likes that all happened before `T`. Deleting the follows from `T` on therefore gives exactly the follows the rule would re-derive from the snapshot's likes, and nothing in the snapshot depends on the future. The real `instakill.db` is only read, never changed.

## Users

We evaluate every user with at least 3 likes before `T` and at least 1 like after `T` on a post that exists in the snapshot. That is **17 of 200 users**. MovieLens users usually rate many movies in a few sessions and then leave, so few of them are still active after `T`. With 17 users the intervals are wide.

## Candidates

For `chronological`, `for_you` and `learned` the script calls `app.services.feed_service.get_feed`, the same function `GET /feed` calls, with `limit = 10` and `now = T`, while the app's database connection points at the snapshot. The candidates are therefore the product's own: every snapshot post except the user's own posts and the posts they had already liked before `T`. The strategies are not re-implemented in the script. `popularity` uses the same candidates.

## Relevance

The relevant posts of a user are the snapshot posts they liked at or after `T`. A post published after `T` cannot be relevant, because no strategy could have shown it at `T`.

## Metric

NDCG@10 with several relevant posts: `DCG = Σ rel_i / log2(i + 2)` over the 10 returned positions (`i = 0..9`, `rel_i = 1` for a relevant post), divided by the DCG of a perfect top 10 (all relevant posts first). One number per user, between 0 and 1. These numbers are **not comparable** with the lab's: in the lab each moment hides one like among 99 random movies, here a strategy ranks the whole candidate set (up to 1 960 posts) and every later like counts.

## Intervals

95 % bootstrap intervals over **users** (2 000 resamples, seed 42): one for each strategy's mean, and a **paired** one for `learned` minus the best baseline, where the same resampled user is used for both systems. The best baseline is the one of the three simple systems with the highest mean in that slice. The verdict is `wins` if the interval is above 0, `loses` if it is below 0, `unclear` if it contains 0. A slice with fewer than 5 users is always `unclear`, because its interval means nothing (with 1 user it has zero width).

## Slices

The user activity groups of the lab, counted with the likes before `T`: `new (<10 likes)`, `casual (10-49)`, `regular (50-199)`, `power (200+)`. In our data they hold 0, 1, 8 and 8 users.

## Results in one paragraph

`chronological` has the highest mean (0.153 [0.078, 0.233]), then `learned` (0.130 [0.047, 0.234]), `popularity` (0.097) and `for_you` (0.058). `learned` minus the best baseline (`chronological`) is −0.022 [−0.118, +0.075] overall: **unclear**. It is unclear in every slice as well. We cannot say that `learned` is better or worse than the simple feeds on our data.

## Known limitations

1. **The model may have seen the future.** `like_model.npz` was trained in the Week 5 lab on the MovieLens likes before the lab's validation cut-off, 2013-03-19 09:55:48 UTC (the 70 % quantile of all likes). Of our 295 evaluation likes (17 users, after 2015-11-22), **0** fall before that date, so the network was not trained on any like we score. However, 86 of them (29 %) fall before the lab's test cut-off (2016-07-10). The lab looked at that period to choose the model. Some of the users' earlier likes, which are legitimately in the snapshot, were also in its training data. Both effects can only make `learned` look slightly better than it is, and it still does not beat `chronological`.
2. **The population is not InstaKill's.** MovieLens is mostly old movies rated years later. At `T` only 31 of the 1 960 snapshot posts are less than a year old, and only 44 of the 295 relevant posts (median age of a relevant post: 9 years). A social network is mostly posts from the last few days. Our slices already show `chronological` as the best baseline in every slice that has 5 or more users. In the lab the group of movies less than a year old was won by `for_you` (0.783 against 0.329 for `learned`). So on a feed of fresh posts, a freshness-driven strategy (`for_you` or `chronological`) would most likely win, not `learned`.
