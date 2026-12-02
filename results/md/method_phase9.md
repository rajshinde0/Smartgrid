#### Next-day waste forecast: target and evaluation

Daily waste is observed kWh during the published low-occupancy intervals. A
local day needs at least 100 usable ten-minute readings. We assume the published
full-record occupancy cutoff was known. Missing days remain gaps. The predictors
are yesterday and last week's waste, trailing weekly and four-week means,
cyclical weekday and month, and vacation status. At least half of each rolling
window must be observed. All historical inputs precede the forecast date.
Partial-day energy is left unscaled.

Each building has chronological training, validation and test partitions. Ridge
uses training-fold standardization and time-series cross-validation. Validation
MAE selects among Ridge, a seeded random forest, persistence and seasonal naive.
Test results measure rolling next-day predictions with fixed model parameters.
No next-day weather observation enters the forecast.