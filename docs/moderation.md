# Moderation: which spam filter

## Default: `SPAM_FILTER=classifier`

Numbers from the Week 9 lab (`week09/solution.ipynb`, run in Colab), on the lab's 76 posts:

| | Dummy (always "not spam") | Classifier (`mshenoda/roberta-spam`) | LLM (`gemma4:e2b-it-qat`, structured output) |
|---|---|---|---|
| precision | 0.00 | **1.00** | 0.96 |
| recall | 0.00 | **0.83** | 0.72 |
| F1 | 0.00 | **0.91** | 0.82 |
| unknown verdicts | 0 | 0 | 0 |
| median latency per post | – | **122 ms** | 588 ms |
| memory / model size | – | 125 M parameters (~500 MB download) | a separate LLM server with a multi-GB model |

Why the classifier: it is better on every quality number (it never flagged a normal post and caught more
spam), it is about 5 times faster, it runs inside the app with no extra server, and it has no prompt, so
text in a post is never read as instructions. The LLM's advantages (a category and a reason, a spam
definition we can change in plain English) are still available on demand in `POST /moderation/check`.

## When it fails

`check()` returns `None` (model missing or download failed, unexpected output; for the LLM also server down,
too slow, or no valid JSON after one retry). The post is still created or changed and its `spam_status` is
`unchecked` (the same for `SPAM_FILTER=off`). Nothing is rejected, deleted or hidden.
`POST /moderation/check` returns `"verdict": null` for the failing filter and the other one still answers.

## One attack it does not resist

Soft, friendly self-promotion. *"My friend and I started a little page about plants, it would mean a lot if you
checked the link in our profile."* is spam by our definition, but it reads like a personal post with no prize,
price or urgency, and both filters let it through (`spam_status` = `ok`). A spammer who writes promotions in this
tone is not flagged.
