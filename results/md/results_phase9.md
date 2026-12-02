#### Next-day waste forecast: held-out results

Validation selections: Persistence (6).

**How to read these errors.** The target is zero on Boys Hostel 96%, Girls
Hostel 92%, Academic 76%, Mess 48%, Library 18% of evaluated days. A mostly-zero
series makes a small mean absolute error cheap, and makes persistence -- carry
yesterday's value forward -- a strong rule rather than a straw man, which is why
validation selected it for every building. Read the skill column as improvement
over copying the same weekday last week, not as evidence that a regression found
a mechanism.

Excluded from ranking: Facilities. No day in the evaluation window carries
qualifying low-occupancy energy, so every candidate scores an identical zero
error. That is an absence of measurable waste, not a perfect forecast.

Ridge beat both baselines on test MAE for 3 of 6 evaluated buildings. Ties or
higher errors occurred for Boys Hostel, Facilities, Girls Hostel.

Random forest beat both baselines on test MAE for 3 of 6 evaluated buildings.
Ties or higher errors occurred for Boys Hostel, Facilities, Girls Hostel.

| building | model | n test | mae kwh | rmse kwh | r2 | skill |
|---|---|---|---|---|---|---|
| Academic | Persistence | 169 | 37.45 | 113.77 | -0.55 | 0.12 |
| Academic | Seasonal naive | 169 | 42.67 | 125.61 | -0.89 | 0 |
| Academic | Ridge | 169 | 35.74 | 90.12 | 0.03 | 0.16 |
| Academic | Random forest | 169 | 33.36 | 88.40 | 0.07 | 0.22 |
| Boys_Hostel | Persistence | 97 | 24.04 | 101.61 | 0.24 | 0.53 |
| Boys_Hostel | Seasonal naive | 97 | 50.88 | 176.19 | -1.28 | 0 |
| Boys_Hostel | Ridge | 97 | 30.57 | 100.40 | 0.26 | 0.40 |
| Boys_Hostel | Random forest | 97 | 26.91 | 103.25 | 0.22 | 0.47 |
| Girls_Hostel | Persistence | 92 | 10.08 | 33.99 | 0.22 | 0.41 |
| Girls_Hostel | Seasonal naive | 92 | 17.21 | 55.70 | -1.10 | 0 |
| Girls_Hostel | Ridge | 92 | 11.72 | 33.26 | 0.25 | 0.32 |
| Girls_Hostel | Random forest | 92 | 12.23 | 33.97 | 0.22 | 0.29 |
| Mess | Persistence | 143 | 31.75 | 62.24 | -0.61 | 0.17 |
| Mess | Seasonal naive | 143 | 38.06 | 68.65 | -0.96 | 0 |
| Mess | Ridge | 143 | 29.78 | 52.19 | -0.13 | 0.22 |
| Mess | Random forest | 143 | 29.87 | 49.44 | -0.02 | 0.22 |
| Library | Persistence | 102 | 33.66 | 46.80 | -0.62 | 0.11 |
| Library | Seasonal naive | 102 | 37.72 | 51.66 | -0.98 | 0 |
| Library | Ridge | 102 | 29.87 | 39.79 | -0.17 | 0.21 |
| Library | Random forest | 102 | 30.51 | 41.39 | -0.27 | 0.19 |
| Facilities | Persistence | 136 | 0 | 0 | - | - |
| Facilities | Seasonal naive | 136 | 0 | 0 | - | - |
| Facilities | Ridge | 136 | 0 | 0 | - | - |
| Facilities | Random forest | 136 | 0 | 0 | - | - |

![Daily measured and forecast low-occupancy energy](../figures/phase9_forecast_vs_actual.png)

*Each building uses its validation-selected model. Gaps denote missing
evaluation dates.*

![Selected forecast skill relative to seasonal naive](../figures/phase9_skill_by_building.png)

*Positive values indicate smaller held-out MAE. Buildings without a defined
skill: Lecture, Facilities.*

| building | days available | days dropped coverage | days dropped history | days eligible | days with low occupancy | zero waste day pct | forecast date | forecast kwh | forecast status |
|---|---|---|---|---|---|---|---|---|---|
| Academic | 1,357 | 142 | 95 | 1,120 | 346 | 75.70 | 2017-11-04 00:00:00+05:30 | 0 | Available |
| Boys_Hostel | 1,357 | 544 | 173 | 640 | 80 | 95.90 | 2017-11-04 00:00:00+05:30 | 0 | Available |
| Girls_Hostel | 1,357 | 564 | 189 | 604 | 91 | 92.40 | 2017-11-04 00:00:00+05:30 | 0 | Available |
| Mess | 1,357 | 274 | 136 | 947 | 667 | 48.30 | 2017-11-04 00:00:00+05:30 | 0 | Available |
| Library | 1,357 | 539 | 144 | 674 | 668 | 17.60 | 2017-11-04 00:00:00+05:30 | 0 | Available |
| Lecture | 1,356 | 1,345 | 11 | 0 | 10 | - | 2017-11-04 00:00:00+05:30 | - | Insufficient eligible days for chronological evaluation |
| Facilities | 1,213 | 192 | 118 | 903 | 0 | 100 | 2017-11-04 00:00:00+05:30 | 0 | Available |

The last available forecasts tie, so they cannot prioritize buildings.