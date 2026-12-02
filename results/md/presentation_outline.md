Nineteen slides for a fifteen-minute slot, **headline first**. The rule
throughout: one idea per slide, the number on the slide, the caveat spoken
aloud. The deck is built by `presentation/build_deck.js`, which reads this
outline for its structure and the result tables for its numbers, so a slide
cannot disagree with this report.

#### Opening

**1. Title and the one-sentence finding** SMARTGRID-X. *"Seven buildings on a
real campus draw 62%-85% of their average power when they are at their
emptiest."* Give the finding before the method. Everything after this slide is
evidence for it.

**2. The problem and the data** Buildings use power when nobody is there, and
measuring it needs energy data *and* occupancy data together. I-BLEND has both:
1-minute meters on 7 IIIT-Delhi buildings plus WiFi device counts, Feb 2014 -
Nov 2017. *Figure:* `fig_00_coverage_timeline.png`.

#### The data, and what was wrong with it

**3. The problem we hit immediately** Occupancy never reads zero -- the minimum
is 1 in every building, because idle phones stay connected. So "empty" is not
measurable, and the question had to be re-specified around a **relative**
low-occupancy threshold: 5% of each building's own 95th-percentile occupancy,
published with a sensitivity curve. *This slide is where the examiner learns we
read our own data.*

**4. Cleaning: what we found and what we did** Lecture is usable in only 18.9%
of its intervals. Negative power factor is a sign convention, not corruption --
dropping those rows would have destroyed most of the Library record. *Figure:*
`fig_01_missing_heatmap.png`.

**5. The judgement call that mattered most** Lecture's meter reads exactly zero
for 25,501 hours. A dead meter and a building genuinely switched off are
identical in the data and opposite in meaning for a waste analysis. We
classified them as a dead meter, logged the reasoning, and ran a sensitivity
check at a 24-hour threshold. Lecture stays in every table with its coverage
visible. *Figure:* `fig_01_zero_run_lengths_lecture.png`.

**6. What a normal day looks like** *Figure:* `fig_02_hourly_profile_all.png`.
Academic peaks in the afternoon and still draws roughly two-thirds of that at 3
a.m. Hostels do the opposite. Facilities is nearly flat -- its consumption
barely knows what time it is.

#### The finding

**7. THE HEADLINE** *Figure:* `fig_05_headline.png`. Give the intensity ratio,
not just the share: Lecture draws 85% of its average power when nearly empty;
Library, the best on campus, still draws 62%.

**8. Is the headline robust?** *Figure:* `fig_05_sensitivity_curve.png`. The
threshold is a judgement, so here is every other threshold from 0% to 20%. The
ranking of buildings does not move.

**9. The same number, computed a second way** *Figure:*
`fig_05_base_load_vs_night.png`. The base load from Model A's intercept against
the observed 02:00-06:00 median. Two unrelated methods agree that the load drawn
whether or not anyone is present is the larger share of consumption. The largest
disagreement is 51%, and it is reported rather than averaged away.

**10. Does it match anyone else?** *Figure:* `fig_05_published_comparison.png`.
Applying Masoso & Grobler's own clock-based definition to our data gives 55.2%
and 55.0% against their published 56%. Different continent, fifteen years apart.
**This is the credibility slide.**

#### The three follow-up questions

**11. Can we predict it? (RQ2)** *Figure:* `fig_04_model_comparison.png`. Six
models, A through F. Occupancy adds +0.107 validation R-squared over a time-only
model, and only +0.078 once outdoor temperature is known, because occupancy and
heat are both seasonal. Near-zero R-squared is the result, not a failure: if
power tracked people there would be no base load to find.

**12. What shapes does a day take?** *Figure:* `fig_03_day_types_academic.png`.
Principal components on daily load profiles, then k-means on the scores. Two
components carry most of the variance, and the clusters correspond to
recognisable day types rather than to noise.

**13. Can we detect it automatically? (RQ3)** *Figure:*
`fig_06_detector_comparison.png`. An occupancy-aware detector against a
time-only one, on injected synthetic anomalies with known positions.

**14. The same comparison, four ways** *Figure:*
`fig_06_confusion_matrices.png`. At a fixed |z| > 3 the occupancy detector looks
*worse*. Adding a feature changes the residual scale, so the same cutoff buys a
different number of alerts -- the comparison was unfair, not informative. Under
a matched alert budget it wins by +0.0018 F1, and on threshold-free ranking by
+0.0151 average precision. Its clearest gain is noticing sustained waste at all.
**The methodological point of the whole project.**

**15. How much of it is just air conditioning?** *Figure:*
`fig_08_waste_decomposition.png`. I-BLEND's own weather file covers 2018 and
does not overlap the analysis window, so outdoor temperature came from Delhi
airport METAR instead. Cooling explains 1-9% of mean power in the buildings
where the split is identifiable at all (Library, Lecture, Facilities are not).
The waste is a scheduling problem, not a thermostat problem -- which makes it
cheaper to fix.

**16. Can we forecast tomorrow's waste?** *Figure:*
`phase9_skill_by_building.png`. A one-day-ahead forecast of low-occupancy
energy, with ridge and a random forest against two naive rules. Persistence was
selected for every scorable building. The target is zero on 18-96% of evaluated
days, which makes a low mean absolute error cheap and makes carrying yesterday
forward a strong rule rather than a straw man. The contribution is the
comparison, not the model: it establishes that daily waste is close to
unpredictable beyond persistence, which is itself a finding -- it arrives in
bursts rather than on a learnable schedule.

#### Closing

**17. Something we found without looking for it** *Figure:*
`fig_04_drift_by_year.png`. Campus consumption grew 32-48% between 2014 and
2017. This also limits the anomaly detector: a model fitted on 2014-2016
re-reports that same growth as an anomaly every day, so a deployed detector
would need periodic refitting.

**18. Limitations, stated before being asked** Occupancy is device counts, not
people. Lecture's coverage is 18.9%. Two of the fitted cooling base temperatures
land on the edge of the scan range, which usually means the parameter was not
identified. And low-occupancy consumption is not the same as *avoidable*
consumption -- separating the two needs a site audit, which is the honest
boundary of what this dataset can support.

**19. Close** What we would do next: a site audit on the two worst buildings,
and a detector that refits as the campus grows. Team, repository and the Colab
notebook.

**Notebook:** `notebooks/07_final.ipynb`.