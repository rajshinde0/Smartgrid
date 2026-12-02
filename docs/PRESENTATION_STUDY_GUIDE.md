# SMARTGRID-X — presentation study guide

Revision notes for the MD3135 Data Science course project viva.
Div CS-K · Batch K1 · Group 03 — Gaurav Shende (12), Rivan Shetty (13),
Gandharv Shinde (17), Rajwardhan Shinde (18).
Vishwakarma Institute of Technology, Pune. Guide: Prof Fatima Inamdar.

Every number here comes from a committed `results/*.csv`. If a figure in this
guide and a figure on a slide disagree, the CSV wins — regenerate the slide.

---

## 1. The one-minute version

> Campus buildings keep drawing power when nobody is in them. We took I-BLEND —
> a public dataset of 1-minute electricity readings and WiFi-based occupancy
> counts from seven IIIT Delhi buildings over nearly four years — and measured
> how much. The answer is that a nearly-empty building still draws **62–85% of
> its average power**. We then asked three follow-up questions: can occupancy
> predict power, can it detect waste automatically, and how much of the waste is
> just air conditioning. The short answers are *barely*, *slightly*, and *very
> little — 1 to 9%*. So the waste is a scheduling problem, not a cooling problem.

**If you say one sentence, say this:** a building at 5% of its normal occupancy
still uses roughly three-quarters of its normal power, and that gap is
schedules, not weather.

---

## 2. The central definition — know this cold

You will be asked why the threshold is a percentage rather than a number.

I-BLEND occupancy **never reads zero.** The minimum in every building is 1,
because WiFi counts idle devices left connected. So "energy used while the
building is empty" is not a quantity this dataset can report. The question has
to be asked about *low* occupancy, against a stated threshold:

```
low occupancy   <=>   occupancy  <=  0.05 x (that building's 95th-percentile occupancy)
```

**Why relative and not absolute:** an absolute cutoff of, say, 10 devices is not
comparable across a 600-person hostel and a 47-person facilities block. Each
building is judged against its own scale.

**Why 5% is defensible even though it is arbitrary:** every headline result is
published alongside a **sensitivity curve from 0% to 20%**. The ranking of
buildings does not change anywhere in that range. So the conclusion does not
depend on the choice — and that is the answer to "why 5%?", not a justification
of 5% itself.

Resulting thresholds, in devices: Academic 12.9, Boys Hostel 21.1, Girls Hostel
9.0, Mess 8.9, Library 9.1, Lecture 14.9, Facilities 0.9.

---

## 3. The three questions and their real answers

### RQ1 — How much energy is used at low occupancy?

**Intensity ratio** = mean power when low-occupancy ÷ mean power overall.

| Building | Intensity ratio | Base load as % of mean |
|---|---|---|
| Lecture | 0.851 | 70.7% |
| Girls Hostel | 0.795 | 70.6% |
| Boys Hostel | 0.748 | 49.7% |
| Mess | 0.742 | 80.1% |
| Academic | 0.737 | 58.8% |
| Library | 0.615 | 71.3% |
| Facilities | no qualifying interval | 82.0% |

Two independent routes to the same conclusion, which is why it is credible:
the **intensity ratio** (measured directly) and the **base load** (the intercept
of Model A, power regressed on occupancy — the power drawn at zero occupants).
They agree that most consumption is independent of how many people are present.

**Facilities has no qualifying interval at all** — its occupancy never drops to
5% of its own p95. Say "not applicable", never "zero waste".

### RQ2 — Can occupancy predict power?

Six models, named A–F. Test MAE in kW, Academic as the example:

| Model | What it uses | Test MAE | Test R² |
|---|---|---|---|
| A | occupancy only | 11.66 | −0.171 |
| B | time only | 11.18 | 0.089 |
| C | time + occupancy | 10.73 | 0.013 |
| D | random forest, time + occupancy | 10.36 | 0.011 |
| E | time + weather | 11.39 | 0.061 |
| F | time + weather + occupancy | 10.96 | −0.025 |

**The answer is "barely", and that is the finding.** Adding occupancy to a
time-only model improves MAE by about half a kilowatt. R² hovers around zero and
goes negative in places, meaning the model is sometimes worse than predicting
the mean. Occupancy is a weak predictor of power — which is itself evidence for
RQ1: if power tracked people, there would be no base load to find.

Do not oversell D. The random forest wins by 0.37 kW over C. That is not a
mechanism, it is a rounding difference.

### RQ3 — Can waste be detected automatically?

Two detectors on injected synthetic anomalies: **T** (time-only baseline) and
**O** (time + occupancy).

| Framing | T | O | Difference |
|---|---|---|---|
| Fixed threshold \|z\| > 3 | 0.294 F1 | 0.280 F1 | **−0.014** |
| Matched alert budget | 0.287 F1 | 0.289 F1 | +0.002 |
| Threshold-free ranking (ROC AUC) | 0.677 | 0.697 | +0.020 |
| Waste events noticed at all (recall) | 0.193 | 0.248 | **+0.055** |

**Occupancy helps, but only once you stop using a fixed threshold.** At
|z| > 3 it looks actively worse. The reason is that adding a feature changes the
residual scale, so the same z-cutoff buys a different number of alerts — the
comparison was unfair to O, not informative about it. Under a matched alert
budget and threshold-free ranking, occupancy is a small genuine gain, and its
clearest benefit is noticing *waste-type* events at all: recall rises from 19%
to 25%.

That reframing — four framings instead of one — is the strongest
methodological point in the project. Be ready to explain why the fixed-threshold
comparison is misleading.

### Phase 8 — how much of it is air conditioning?

This closed the project's biggest limitation. I-BLEND's own weather file covers
March–June 2018 and has **zero overlap** with the study window, so it is
unusable. We pulled **METAR** reports for Delhi airport (ICAO VIDP) from the
Iowa State archive, which covers the window exactly.

Cooling degree hours with an ASHRAE-style changepoint base temperature fitted
per building (scanning 16–30 °C). Weather's share of mean power:

| Building | Base °C | Mean power | Weather share |
|---|---|---|---|
| Academic | 27 | 21.4 kW | **4.0%** |
| Boys Hostel | 16 | 24.5 kW | **9.0%** |
| Girls Hostel | 30 | 11.9 kW | 1.1% |
| Mess | 30 | 17.5 kW | 1.3% |

**Cooling explains 1–9%. Schedules explain the rest.** This is the result that
turns the project into an actionable recommendation: the remedy is switching
things off and fixing timetables, not adjusting setpoints.

**Caveat to volunteer before you are asked:** Boys Hostel's base temperature
fitted at 16 °C and Girls/Mess at 30 °C — both ends of the scan range. A
parameter that lands on its own boundary is usually telling you the model did
not identify it. Library and Lecture returned no identifiable decomposition at
all.

### Phase 9 — can we forecast tomorrow's waste?

The newest phase, and **its headline is a negative result.**

Target: each building's daily low-occupancy energy in kWh. Predictors:
yesterday's waste, the same weekday last week, trailing 7- and 28-day means,
cyclical weekday and month, vacation flag. Four candidates: **ridge**, **random
forest**, **persistence** (carry yesterday forward), **seasonal naive** (same
weekday last week). Selection on validation MAE, reported on a later test split.

**Persistence was selected for all six scorable buildings.** Neither fitted
model earned its place.

| Building | Persistence MAE | Ridge MAE | Forest MAE | Target zero on |
|---|---|---|---|---|
| Academic | 37.4 | 35.7 | **33.4** | 76% of days |
| Boys Hostel | **24.0** | 30.6 | 26.9 | 96% of days |
| Girls Hostel | **10.1** | 11.7 | 12.2 | 92% of days |
| Mess | 31.8 | **29.8** | 29.9 | 48% of days |
| Library | 33.7 | **29.9** | 30.5 | 18% of days |
| Facilities | 0.0 | 0.0 | 0.0 | **100% — excluded** |

**The explanation is in the last column.** The target is zero on most days, so a
low mean absolute error is cheap and "yesterday was zero, so tomorrow is zero"
is a strong rule rather than a straw man. The fitted models do edge ahead on
three of five scorable buildings on the test set, but that is a post-hoc
observation — it is not what an honest selection rule chose.

**How to present this as a strength:** the contribution is the comparison, not
the model. It establishes that daily low-occupancy energy is close to
unpredictable beyond persistence, which is itself a finding — the waste arrives
in sporadic bursts, not on a learnable schedule. We reported that instead of
tuning until something won.

---

## 4. Data quality — the slide people ask about

| Building | Usable % | Power missing | Note |
|---|---|---|---|
| Academic | 90.5% | 2.0% | the workhorse building |
| Facilities | 85.7% | 4.7% | starts Jul 2014, not Feb |
| Mess | 80.5% | 11.2% | |
| Boys Hostel | 61.5% | 30.7% | two meters (mains + UPS) |
| Library | 60.8% | 30.4% | |
| Girls Hostel | 60.0% | 32.4% | two meters |
| Lecture | **18.9%** | 80.2% | 25,501 meter-off hours |

**Lecture Block is barely present** — 81% of its power readings are missing and
it is excluded from most analysis, including Phase 9 (only 11 of 1,356 days had
enough coverage). It shows the *highest* intensity ratio at 0.851, so if you
quote the 85% figure, say which building it is and that its coverage is 19%.

Nothing was ever deleted for being an outlier. Values outside plausible limits
are **flagged**, never dropped, and every table reports its coverage.

---

## 5. Slide-by-slide anchors

Nineteen slides for a fifteen-minute slot — roughly 45 seconds each. One number
or idea per slide. Build it with `node presentation/build_deck.js`.

**Opening**

1. **Cover** — the one-sentence finding, before any method. Team, course.
2. **Buildings use power when nobody is there** — seven buildings, Feb 2014 – Nov 2017, about 195,400 ten-minute intervals each.

**The data, and what was wrong with it**

3. **The problem we hit immediately** — occupancy never reads zero, so the question was re-specified around a relative threshold. *This is where the examiner learns you read your own data.*
4. **Cleaning: what we found** — Lecture usable in 18.9% of intervals; negative power factor is a sign convention, not corruption.
5. **The judgement call that mattered most** — 25,501 hours of exact zeros. Dead meter or switched-off building? Identical in data, opposite in meaning.
6. **What a normal day looks like** — power does not fall to zero overnight. That gap is the whole project.

**The finding**

7. **The headline** — Lecture 85%, Library 62%. Quote the intensity ratio, not only the energy share.
8. **Is the headline robust?** — the 0–20% sensitivity curve. The ranking never moves.
9. **The same number, a second way** — Model A's intercept against the 02:00–06:00 median. Largest disagreement 51.3%, reported not hidden.
10. **Does it match anyone else?** — 55.3% and 55.0% against Masoso & Grobler's published 56%. **The credibility slide.**

**The follow-up questions**

11. **Can occupancy predict power?** — models A–F. R² ≈ 0. Barely, and that is the finding.
12. **What shapes does a day take?** — PCA on daily load profiles, then k-means. Covers the dimensionality-reduction unit.
13. **Can waste be detected automatically?** — the two detectors on injected anomalies with known positions.
14. **The same comparison, four ways** — the table. Fixed threshold −0.014, matched budget +0.002, ROC +0.020, waste recall +0.055. **The methodological point of the project.**
15. **How much is air conditioning?** — 1.1–9.0%. Therefore schedules, not thermostats.
16. **Can we forecast tomorrow's waste?** — the table. Persistence selected everywhere; the target is 18–96% zeros; the comparison is the contribution.

**Closing**

17. **Something we found without looking** — campus consumption grew 32–48%, which also limits the detector.
18. **Limitations, stated before being asked** — device counts not people; Lecture's coverage; two base temperatures on the scan boundary; measured is not avoidable.
19. **What we would do next** — site audit, a refitting detector, setback schedules. Team and links.

---

## 6. The hard questions

**"Your R² is almost zero. Isn't your model useless?"**
The model is not the product — the measurement is. A near-zero R² for occupancy
predicting power *is* the result: it means consumption is largely independent of
occupancy, which is exactly why there is a base load to report. We publish the
weak scores rather than hiding them because they support the headline.

**"Why does occupancy make the detector worse?"**
It does not; the fixed-threshold comparison was unfair. Adding a feature changes
the residual distribution, so |z| > 3 issues a different number of alerts for
each detector. Under a matched alert budget and threshold-free ranking,
occupancy is slightly better, and it raises waste-event recall from 19% to 25%.

**"Your forecasting model lost to 'copy yesterday'. Why include it?"**
Because that is the honest result, and the comparison is informative. The target
is zero on 18–96% of days depending on the building, which makes persistence a
strong rule. Learning that daily waste is unpredictable beyond persistence tells
a facilities manager something real: it arrives in bursts, so you cannot schedule
around it — you have to detect it.

**"Isn't WiFi device count a bad proxy for occupancy?"**
Yes, and it is the project's main limitation. It counts devices, not people —
one person with a phone and a laptop counts twice, and idle devices never
disconnect, which is why occupancy never reads zero. That is precisely why the
threshold is relative to each building's own 95th percentile rather than
absolute.

**"Could the waste just be essential equipment — servers, fridges, lifts?"**
Partly, certainly. We measure low-occupancy *consumption*; we never claim all of
it is avoidable. Establishing avoidability needs a site audit. That caveat is in
the report and the conclusion, not added under questioning.

**"Why not use deep learning?"**
With a near-zero R² from the linear models and a random forest beating them by
0.37 kW, the signal is not there to be found by a bigger model. We spent the
effort on measurement validity — the sensitivity curve, four detector framings,
and a literature cross-check — rather than on model capacity.

**"How do we know you did not tune on the test set?"**
Splits are chronological and never shuffled: 70/15/15, with `TimeSeriesSplit`
for cross-validation inside the training portion only. Phase 9 selects on
validation MAE and reports on a later test period. Every judgement call is in
the 53-row decision log in §7 of the report.

---

## 7. Things not to claim

- **Not** "buildings waste 75% of their energy." It is 62–85% of *average
  power during low-occupancy intervals*, and some of it is essential load.
- **Not** "Facilities has zero waste." It has no interval meeting its own
  threshold, so the metric is undefined.
- **Not** "the forecast predicts tomorrow's waste." The selected model is
  persistence, and tomorrow's published figure is 0.0 kWh for every building
  because the archive's last day genuinely carries none.
- **Not** "occupancy improves anomaly detection." Only under a matched budget or
  threshold-free ranking, and the gain is small.
- **Not** "weather explains the waste." It explains 1–9%.

---

## 8. If the dashboard is demoed live

`streamlit run dashboard/app.py` — six tabs.

Know in advance: **the Waste forecast tab shows 0.0 kWh for every building.**
That is correct, not a bug — the record's final day has no qualifying
low-occupancy energy and the selected model carries yesterday forward. Say so
before anyone notices.

The Machine Learning Lab is the only part that fits anything, and it is
deliberately separate: live fits are session-only and nothing in `dashboard/`
writes to `results/` or `data/`, so what is on screen can never drift from the
report.
