# Model card: LARE heuristic screening index

## Intended use

Software development, synthetic-data demonstrations, and controlled evaluation of a transparent calculation pipeline. The output is an exploratory screening index intended to make input handling and factor contributions inspectable.

## Out-of-scope use

The model is not a landslide forecast, probability estimate, official warning, engineering certification, or basis for evacuation, land-use approval, insurance, or emergency dispatch. The names WATCH, WARNING, and VERY_HIGH are software bands only.

## Model type

A deterministic, hand-authored weighted index. It is not trained on historical landslide events and has no measured accuracy, calibration, sensitivity, specificity, lead time, or false-alarm rate.

## Inputs

Rainfall totals, soil moisture, slope angle, a supplied susceptibility index, and 24-hour ground displacement. Location and time are retained as observation metadata; no spatial lookup, terrain model, weather forecast, or temporal trend model is performed.

## Defaults and limitations

Default weights and normalization bounds in src/lare/risk.py are illustrative placeholders. They are not taken from a local field study and are not universal physical thresholds. Static susceptibility must come from an independently reviewed source if used. Sensor outages, biased siting, unit errors, clock drift, and poor calibration can materially distort the index.

Missing inputs are handled by weight renormalization only when at least 60% of total factor weight is present. This rule does not guarantee that the remaining measurements are representative or safe to rely on.

## Validation required before operational use

1. Define the geographic and geological operating domain with qualified local experts.
2. Collect quality-controlled, time-aligned station and event data with documented provenance.
3. Pre-register thresholds, evaluation windows, missing-data policy, and alert semantics.
4. Evaluate on held-out locations and later time periods, including rare-event and no-event periods.
5. Quantify missed events, false alarms, calibration, lead time, and subgroup/geographic performance.
6. Conduct shadow deployment, human review, incident exercises, and formal approval by responsible authorities.
7. Monitor sensor drift, data quality, model changes, and operational outcomes; retain rollback capability.
