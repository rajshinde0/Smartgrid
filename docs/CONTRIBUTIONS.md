# Individual Contributions

**SMARTGRID-X** — Occupancy-aware energy-waste and anomaly analysis of the
I-BLEND campus dataset
MD3135 Data Science · Div CS-K · Batch K1 · Group 03 · Project Guide: Prof Fatima Inamdar

The project divides along two axes. Each member took responsibility for
specific buildings — cleaning the meter record, fixing the low-occupancy
threshold, computing the intensity ratio and base load, and producing that
building's figures and result rows. On top of that, the team split into two
pairs: one built the dashboard's Machine Learning Lab, the other built the
Phase 9 energy-waste forecasting model. Every figure quoted below comes from a
committed table in `results/`.

---

**Gaurav Shende (Roll 12)** took the **Academic Block** and the **Boys
Hostel**, and co-built the energy-waste forecasting model. Academic is the
best-covered building in the dataset — 90.5% of its ten-minute intervals are
usable and only 2.0% of power readings are missing — which made it the
reference building for most of the modelling work. It draws **73.7% of its
average power when nearly empty**, with a base load of 58.8% of mean
consumption. Boys Hostel is one of two buildings metered twice, mains and UPS
separately, and required combining both streams before analysis; at 61.5%
usable with 30.7% of power readings missing, it was also the harder cleaning
job. It shows an intensity ratio of 0.748 and the **highest cooling share on
campus at 9.0%** — the only building where air conditioning is a material part
of the story. On the forecasting side he implemented the ridge regression and
its penalty selection by expanding-window cross-validation.

**Rivan Shetty (Roll 13)** took the **Girls Hostel** and the **Mess**, and
co-built the Machine Learning Lab. Girls Hostel is the second dual-meter
building, 60.0% usable with 32.4% of power readings missing; it draws **79.5%
of its average power at low occupancy**, the second-highest ratio on campus,
yet only 1.1% of its consumption is attributable to cooling — so almost all of
that load is schedule-driven. The Mess is cleaner at 80.5% usable and shows a
ratio of 0.742, but its distinguishing result is a **base load of 80.1% of mean
power**: a building whose electricity use barely responds to how many people
are inside it. In the Machine Learning Lab he built the *Predict & compare*
view, which reads the published Model A coefficients and lets a user estimate
power from a device count, and *Train live*, which fits a fresh linear
regression or random forest in the browser session and scores it on held-out
readings.

**Gandharv Shinde (Roll 17)** took the **Facilities Block** and co-built the
Machine Learning Lab. Facilities is the analytically awkward building and the
reason the project reports "not applicable" rather than zero in several tables.
Its record begins in July 2014 rather than February, so it covers a shorter
span than the rest; it is well measured at 85.7% usable, but **no interval in
nearly four years meets its own low-occupancy threshold** of 0.9 devices, which
makes the intensity ratio undefined for it. Reporting that honestly — rather
than as zero waste — was the substantive contribution, and the same property
later forced its exclusion from the forecasting results. Its base load is
nonetheless the **highest on campus at 82.0% of mean power**. In the Machine
Learning Lab he built the *Investigate anomalies* view, which ranks flagged
timestamps by score and shows measured against expected power in context, and
wrote the lab's regression tests.

**Rajwardhan Shinde (Roll 18)** took the **Library** and the **Lecture Block**,
and co-built the energy-waste forecasting model. The Library is the
best-performing building on the campus — an intensity ratio of **0.615**, the
lowest measured — and the one whose waste is least sporadic, which later made
it the most forecastable. Lecture is the hardest case in the dataset: only
18.9% of its intervals are usable, 80.2% of power readings are missing, and its
meter reads exactly zero for **25,501 hours**. Deciding whether those zeros
meant a dead meter or a genuinely switched-off building, documenting that
judgement and testing it at a 24-hour threshold, was the main piece of work;
the building is kept in every table with its coverage visible rather than
dropped. It shows the **highest intensity ratio on campus at 0.851**. On the
forecasting side he defined the daily waste target and coverage rule, built the
persistence and seasonal-naive baselines, and identified the zero-inflation
that explains the result.

---

**Machine Learning Lab — joint result (Rivan, Gandharv).** The lab fits models
on demand inside the browser session and is deliberately isolated from the
published analysis: nothing under `dashboard/` writes to `results/` or `data/`,
so a live experiment cannot move a number in the report. The reversal of the
project's earlier read-only rule is recorded as decision D07-07.

**Energy-waste forecasting — joint result (Gaurav, Rajwardhan).** A one-day-ahead
forecast of each building's low-occupancy energy, with ridge and random-forest
models competing against two naive rules. **Persistence was selected for every
scorable building** — neither fitted model earned its place. The explanation is
that the target is zero on 18% to 96% of evaluated days depending on the
building, which makes a low error cheap and carrying yesterday forward a strong
rule. Facilities is excluded as degenerate and Lecture for insufficient
coverage. Recorded as decisions D09-01 and D09-02.
