# UK Gender Pay Gap: Did It Narrow for the Same Employers?

**The median reported gap fell from 10.0% to 7.1% among the 7,403 employers that reported in both 2017/18 and 2025/26. For all reporters, it fell from 9.3% to 8.0%.** The larger decline in the matched group is why a reporting scorecard should show both views: they answer different questions.

![Comparison of reported median hourly gaps and movement toward or away from zero. All plotted values appear in the tables below.](reports/pay-gap.svg)

## Results

Each median below gives one vote to each employer’s published median hourly pay gap. A positive gap means the median hourly pay for women was lower; a negative gap means it was higher. The denominator of the publisher's employer-level percentage is men’s median hourly pay.[1][3]

| Sample | 2017/18 employers | 2017/18 median gap | 2025/26 employers | 2025/26 median gap |
|---|---:|---:|---:|---:|
| All reports in that year | 10,569 | 9.30% | 11,209 | 8.00% |
| Same IDs in both years | 7,403 | 10.00% | 7,403 | 7.10% |
| IDs observed only in that year | 3,166 | 7.60% | 3,806 | 10.12% |

The 7,403 matched IDs cover **70.0%** of the baseline reports and **66.0%** of the follow-up reports. The baseline-only and follow-up-only groups are different rosters. Their differing medians show why comparing all employers mixes within-employer movement with changes in who reported; the figures are not an additive decomposition.

| Absolute gap movement among matched employers | Count | Share of 7,403 |
|---|---:|---:|
| Closer to zero | 4,519 | 61.0% |
| Same distance from zero | 280 | 3.8% |
| Farther from zero | 2,604 | 35.2% |

- **The median within-employer signed change was −2.0 percentage points.** This is the median of the 7,403 individual changes, not the −2.9-point difference between the matched endpoint medians. The median change in absolute distance from zero was also −2.0 points.
- **789 of 5,838 employers (13.5%)** with a positive baseline gap reported zero or a negative gap at follow-up. A smaller signed gap is not always closer to zero, which is why both measures are reported.
- **Size sensitivity:** Restricting to the 6,992 matched IDs in a reported size band of 250+ at both endpoints leaves the median signed change at −2.0 points. In that subset, 4,298 (61.5%) moved closer to zero. The primary result includes smaller and unspecified size bands.

**Reporting recommendation:** Put the all-reporter median, the matched change and matched coverage on the same scorecard. Investigate large changes and incomplete coverage before attributing movement to an employer’s pay practices.

## Data and method

- **Grain:** one `EmployerId` per reporting year. `EmployerId` is a service-issued key. The 2017/18 and 2025/26 annual CSVs were downloaded on December 12, 2026. On that date, 2025/26 was the latest reporting year whose deadlines had passed.[1][4][5]
- **Transform:** Python validates unique keys and the expected fields and converts gap numbers to fixed-point integers without rounding. SQLite joins the two endpoints by ID, ranks observations for exact medians and reconciles the report and paired counts. Size breakdowns use baseline size, not the follow-up size.
- **Two changes:** Signed change is follow-up gap minus baseline gap. Change in distance from zero is `abs(follow-up gap) - abs(baseline gap)`. Negative values mean a decrease in the respective measure; a tie is defined at the published precision.
- **Limitations:** The reporting guidance for England, Scotland and Wales generally uses a threshold of 250 employees on the relevant snapshot date.[2] The files contain employer-submitted reports, not payroll records. One unmatched 2017/18 report has a gap above 100%; it is retained as published. Excluding it would change the all-reporter baseline median from 9.30% to 9.25%, without changing the matched results. These unweighted employer summaries are not employee-level estimates or comparisons for the same role. Matching a service ID does not establish an unchanged workforce or legal structure. Absence at either endpoint does not establish entry, exit, or non-compliance. The comparison is descriptive, not causal, and says nothing about the trajectory between endpoints.

## Reproduce

Python 3.12+; standard library only. Run from the repository root:

```bash
python -m unittest discover -s tests -v
python report.py
```

The full build downloads both official CSVs into the Git-ignored `.cache/` directory, checks row counts and SHA-256 of the sorted, normalized analysis fields against [`data/source-lock.json`](data/source-lock.json), and generates [`summary.json`](reports/summary.json) and [`pay-gap.svg`](reports/pay-gap.svg). The lock also records the file hashes observed at retrieval for provenance; only the analysis fields are enforced because the service can update contact details or revise reports. If those fields change, the full build stops with a source-drift error rather than silently changing its findings. An existing verified cache can still rebuild the study.

The repository publishes aggregate results only, not the source CSVs or an employer-level extract. To regenerate the chart offline from the committed aggregates, run `python report.py --chart-only`. This redraws the chart; it does not re-estimate the metrics. Both modes accept `--out-dir`; the full build also accepts `--cache-dir`.

## Sources

[1] https://gender-pay-gap.service.gov.uk/Viewing/download
[2] https://www.gov.uk/government/publications/gender-pay-gap-reporting-guidance-for-employers/when-to-report
[3] https://www.gov.uk/government/publications/gender-pay-gap-reporting-guidance-for-employers/making-your-calculations
[4] https://gender-pay-gap.service.gov.uk/viewing/download-data/2017
[5] https://gender-pay-gap.service.gov.uk/viewing/download-data/2025
