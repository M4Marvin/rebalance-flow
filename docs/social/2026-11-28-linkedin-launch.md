# LinkedIn post — rebalance-flow launch (Nov 28 2026)

Drafted by Inkling 2 Mini, curated for accuracy. Recommended: **V3** (the
data-bug hook is the most concrete and it is true). V1/V2 kept as alternates.

---

## V3 — recommended (story-shaped)

**The typed frontend caught two wrong dates before I did.**

I was rebuilding rebalance-flow, a tool that sizes the forced buying behind S&P 500 additions. Two index addition dates in the old hardcoded data were wrong by three months. I checked the Wikipedia membership records and both were off. The pipeline now corrects itself against those records.

When a stock joins the S&P 500, roughly $7 trillion of passive money follows the index, and every tracking fund buys the stock around the effective date. rebalance-flow estimates that forced buy for any stock: the dollars index funds must spend, in days of average trading volume.

A stock at 12% public float with $5M daily share volume needs $1.75B, or 1.4 days of trading. At 50% float, the same stock needs $7.3B, 5.8 days. The spread is the point: float changes the math.

It ranks non-members that clear the index's own bar: $20.5B market cap, $50M daily dollar volume. It charts real price and volume 10 trading days around each past addition.

The design rule under it: never invent numbers. Unknown float is labeled as an assumption. Unknown earnings keep the stock in the screen with a flag. Announcement dates are not public, so they show as a dash.

Public data only: Wikipedia membership dates, exchange prices, SEC filings. FastAPI and Postgres behind it, Effect UI, a new Elm-architecture framework.

### Accuracy note (apply before posting)

The V3 hook says the *frontend* caught the date bug; the faithful version is
that the *backend rebuild* caught it (the typed frontend caught a different
bug: the old app's prose QC notes violating the new structured contract).
Corrected hook paragraph:

> **The rebuild caught two wrong dates that had shipped months earlier.**
>
> I was rebuilding rebalance-flow, a tool that sizes the forced buying behind S&P 500 additions. The event dates that came out of the new pipeline did not match the hardcoded ones in the old code. I checked the Wikipedia membership records: the hardcoded dates were wrong by three months. The pipeline now corrects itself against those records.

---

## V1 — short

**Roughly $7 trillion of passive money follows the S&P 500.**

When a stock joins, every tracking fund buys. I built rebalance-flow to estimate that forced buy: dollars index funds spend in days of trading volume. A stock at 12% float with $5M daily volume needs $1.75B, 1.4 days of trading. At 50% float, $7.3B and 5.8 days.

It ranks eligible non-members and charts price and volume at past additions. Public data only. Unknown floats are labeled as assumptions.

---

## V2 — standard

**Every S&P 500 addition forces $7 trillion of buying.**

I built rebalance-flow to size that forced buy: dollars index funds spend, in days of average trading volume. A stock at 12% public float with $5M daily share volume needs $1.75B, 1.4 days of trading. At 50% float, the stock needs $7.3B, 5.8 days.

It ranks non-members that clear the bar ($20.5B market cap, $50M daily dollar volume) and charts price and volume around every past addition.

The design rule: never invent numbers. Unknown float is labeled as an assumption. Unknown earnings keep a stock in the screen, flagged. Announcement dates are not public, so they show as a dash.

The typed frontend caught a data bug: two index addition dates in the old hardcoded data were wrong by three months. The new pipeline corrects itself against Wikipedia records.

Public data only: Wikipedia membership dates, exchange prices, SEC filings. FastAPI and Postgres behind it, Effect UI in front.

---

## FINAL — shipped-this-week framing (marketing voice), Nov 28 2026

Supersedes V1–V3 above. Inkling-drafted, curated ("gets forced to buy" →
"must buy"). Copy-paste ready:

Shipped this week: rebalance-flow. 📈

When a stock joins the S&P 500, every fund tracking the index must buy it around the effective date. Roughly $7 trillion follows that index.

This tool estimates that forced buy for any stock, in days of average trading volume.

12% public float with $5M daily share volume: about $1.75B of forced buying. 1.4 days of normal trading.
50% float: $7.3B. 5.8 days.

Float changes the math. The tool makes it visible.

It also screens stocks outside the index against the S&P's own bar: $20.5B market cap and $50M daily dollar volume. And it charts real price and volume around every past addition, 10 trading days before through 10 after the effective date.

Two details from the build worth sharing. 🔍

The first version hardcoded index addition dates. Two of them disagreed with the clean pipeline. I checked Wikipedia's membership records. They were wrong by three months. The final pipeline pulls those dates from Wikipedia and corrects itself on every run.

And the design rule: the app never invents numbers. Unknown float gets labeled as an assumption. Unknown earnings keep the stock in the screen with a flag. Announcement dates are not public, so they show as a dash.

Public data only: Wikipedia membership dates, exchange prices, SEC filings. FastAPI and Postgres behind it. The frontend runs on Effect UI, a new frontend framework built on Elm's architecture.

The first version went out fast. Then I rebuilt the frontend and the backend cleanly. That is the version shipping now. ✅

#fintech #trading #python #fastapi #dataviz
