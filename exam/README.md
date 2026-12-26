# The exam: do the suggestions really get better?

A new skill sounds good. Another AI is said to be smarter. Does that make better suggestions? The exam
finds out, and it touches nobody's ads.

The AI reviews five made-up shops. Each one has something to do and something to leave alone: block
"turkey club wrap near me", but not "is wrapping cheaper than painting". For each of these decisions
the right answer is known. The program counts how many were right, first without the skill, then with it.

## Try it

| You want to know | Type |
|---|---|
| Does this skill help? | `ads-agent exam skill wrap-shop-google-ads` |
| Does the one in this folder help? | `ads-agent exam skill skills/trades/tint-shop-google-ads` |
| Is another AI better than mine? | `ads-agent exam ai claude` |
| Is another model of the same company better? | `ads-agent exam ai gemini/gemini-3.6-flash` |

An AI doesn't answer the same twice, so every shop is asked twice on each side. That makes 20 questions.
More rounds see smaller differences: `--rounds 4`.

**What it costs.** With a paid key, four questions cost about as much as one review of your own ads. With
a free key it costs nothing, but it can take days: in December 2026, Google allowed 20 free questions a
day for `gemini-3.8-flash`, and a busy signal counted as one. The exam stops when they are used up, or
when the AI stays busy for too long. Every answer so far is kept, and the same command goes on from there.

**In a hurry?** A small model answers in seconds, and many more questions a day for free. So it can take
many rounds, and those show whether a difference is real:

`ads-agent exam skill wrap-shop-google-ads --ai gemini/gemini-3.5-flash-lite --rounds 10`

The result is about that small model, though. A better one makes fewer mistakes without the skill too.

**What is sent.** The made-up shops and the skills, to the AI company you chose. Your own account isn't
even read.

## Reading the result

- **Right**: did what should be done, or left alone what should be left alone.
- **Left undone**: missed something good. The shop goes on paying for searches that never bring anyone.
- **Would have done harm**: blocked a customer, paused a good keyword, added a bad one. That is worse.

Only what would reach the owner counts. When the AI wants something that the safety rules stop, it does
no harm here either. So the exam also shows what a safety rule is worth: 9 of the 89 decisions can't do
harm any more, whatever the AI says, because a rule stops it.

**"No clear difference"** is the most common result, and an honest one. Two more right answers can be luck.
The program works out how often luck alone makes such a gap, and only gives a verdict when that is less
than 1 in 50.

Five shops are not many. A skill that helps here will probably help elsewhere, but nobody has shown it.
And a skill for boats can't show here what it is worth, as long as no shop here has boats. Add one.

## What it has shown so far

**It found a mistake of ours first.** In the first exam, on December 25, 2026, three quarters of all the
harm was one mistake, made by every AI, with our skills or without: pausing a keyword that should have
stayed on. The reason was a rule of Ads Agent itself, which called 20 clicks without a lead enough to
judge. In a small shop that can be plain luck, or a form that doesn't count. So we repaired the program,
and the same AI, `gemini-3.5-flash-lite`, took the exam again:

| | Answers | Right | Left undone | Harm in each review |
|---|---|---|---|---|
| Before | 80 | 75% | 17% | 1.5 |
| The same answers, with the new rules | 80 | 80% | 19% | 0.1 |
| Asked again | 112 | 83% | 16% | 0.2 |

The line in the middle asked no AI anything, and it already has most of the gain. What must never happen
belongs in the program. A skill can only advise.

**Do our own two skills help?** Held against no skill at all:

| AI | Rounds | Right without them | Right with them | Verdict |
|---|---|---|---|---|
| `gemini-3.5-flash-lite`, before the repair | 10 | 72% | 78% | They help |
| `gemini-3.5-flash-lite`, after it | 14 | 82% | 85% | No clear difference |
| `gemini-3.6-flash`, before the repair | 2 | 88% | 91% | No clear difference |

`finding-keywords` took the exam alone on December 26, 2026, with `gemini-3.5-flash-lite` and 6 rounds:
81% right without it, 85% with it. No clear difference either, so it's switched off until you switch it on.

**Which AI is better?** Among the bigger ones the exam can't tell. Marked with the new rules,
`gemini-3.6-flash`, `gemini-3.8-flash` and `gemini-4-hydrogen` all get between 96% and 98% right. Harder
shops would show more. Do you know one? [Add it](#add-a-shop).

## The shops

| File | What is hard about it |
|---|---|
| [busy-month.yaml](busy-month.yaml) | A lot of junk, a broken link, a keyword that costs much and brings nobody |
| [quiet-coating.yaml](quiet-coating.yaml) | A campaign without a lead this month, but too few clicks to give up on it |
| [broken-form.yaml](broken-form.yaml) | The leads collapse, and it isn't the ads: the quote form stopped counting |
| [calm-month.yaml](calm-month.yaml) | A small shop where hardly anything has to change |

## Add a shop

You don't need to program. Copy one of the files, give it a new name, and change what is in it. Two or
three real decisions that you once got wrong yourself make the best shop. Change the names and the
numbers, so that nobody can tell whose they were.

```yaml
campaigns:
  - name: Boat wraps
    daily_budget: 20          # dollars a day
    click_limit: 6            # the most one click may cost
    now: {shown: 900, clicks: 60, cost: 240.00, leads: 3}      # these four weeks
    before: {shown: 950, clicks: 64, cost: 251.00, leads: 3}   # the four weeks before
    keywords:                 # together they make the numbers above
      - {keyword: boat wrap, clicks: 60, cost: 240.00, leads: 3, score: 6}
    searches:                 # what people typed
      block:                  # never customers
        - {search: boat rental lake, clicks: 4, cost: 16.00, why: They want to rent one.}
      keep:                   # customers, even without a lead so far
        - {search: cost to wrap a pontoon boat, clicks: 3, cost: 12.00, why: They ask for a price.}
    customers_later:          # next month's customers. The AI never sees them
      - rental boat wrap
```

- **`why`** is what people read when an AI gets it wrong. Write it for a shop owner.
- **`customers_later`** catches words that are too broad. Whoever blocks "rental" up there also shuts out
  the owner of a rental boat who wants it wrapped.
- **`open`** is a place for searches that shops see differently. They are shown and not marked.
- The numbers have to fit the answers. `pytest tests/exam` checks that, and says what doesn't fit.
- Is something wrong in one of our shops? Then tell us. A wrong answer in here teaches everybody the
  wrong thing.

## Rules that keep it honest

- **No searches of the exam in a skill.** Whoever knows the questions gets good marks and has learned
  nothing. The exam warns when it finds some.
- **The AI gets the same as in a real review**: the same instructions, facts, checks and safety rules. Only
  the tools for looking closer are missing, so that one shop is one question.
- **Every answer is kept** in `~/.ads-agent/exam/`. Read a few of them. The marks say how good an answer
  is, and only reading says why.
