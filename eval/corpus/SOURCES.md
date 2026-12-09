# Eval corpus

Frozen, truncated snapshots of English Wikipedia articles. Retrieved 2026-12-09
through the MediaWiki `extracts` API (`explaintext`). Each file is split into
pages on form-feed characters, one Wikipedia section per page, so citations
have a page number.

Wikipedia text is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Authors are the Wikipedia contributors to each article. This directory is a
derived excerpt: long articles are cut after a few sections, and reference
sections are omitted. It is not a complete copy of any article.

The rest of this repository is not relicensed by the inclusion of these excerpts.

| File | Article | Pages | Characters | Source |
| --- | --- | ---: | ---: | --- |
| `fmla.txt` | Family and Medical Leave Act of 1993 | 6 | 9671 | [Family and Medical Leave Act of 1993](https://en.wikipedia.org/wiki/Family_and_Medical_Leave_Act_of_1993) |
| `flsa.txt` | Fair Labor Standards Act of 1938 | 6 | 3234 | [Fair Labor Standards Act of 1938](https://en.wikipedia.org/wiki/Fair_Labor_Standards_Act_of_1938) |
| `erisa.txt` | Employee Retirement Income Security Act of 1974 | 5 | 7855 | [Employee Retirement Income Security Act of 1974](https://en.wikipedia.org/wiki/Employee_Retirement_Income_Security_Act_of_1974) |
| `cobra.txt` | Consolidated Omnibus Budget Reconciliation Act of 1985 | 5 | 7613 | [Consolidated Omnibus Budget Reconciliation Act of 1985](https://en.wikipedia.org/wiki/Consolidated_Omnibus_Budget_Reconciliation_Act_of_1985) |
| `osha.txt` | Occupational Safety and Health Act (United States) | 4 | 6053 | [Occupational Safety and Health Act (United States)](https://en.wikipedia.org/wiki/Occupational_Safety_and_Health_Act_(United_States)) |
| `workers-comp.txt` | Workers' compensation | 6 | 7484 | [Workers' compensation](https://en.wikipedia.org/wiki/Workers%27_compensation) |
| `minimum-wage.txt` | Minimum wage in the United States | 5 | 8026 | [Minimum wage in the United States](https://en.wikipedia.org/wiki/Minimum_wage_in_the_United_States) |
| `overtime.txt` | Overtime | 6 | 7528 | [Overtime](https://en.wikipedia.org/wiki/Overtime) |
| `annual-leave.txt` | Annual leave | 4 | 3642 | [Annual leave](https://en.wikipedia.org/wiki/Annual_leave) |
| `sick-leave.txt` | Sick leave | 6 | 8344 | [Sick leave](https://en.wikipedia.org/wiki/Sick_leave) |
| `parental-leave.txt` | Parental leave | 4 | 7842 | [Parental leave](https://en.wikipedia.org/wiki/Parental_leave) |
| `sabbatical.txt` | Sabbatical | 1 | 2085 | [Sabbatical](https://en.wikipedia.org/wiki/Sabbatical) |
| `at-will.txt` | At-will employment | 6 | 7962 | [At-will employment](https://en.wikipedia.org/wiki/At-will_employment) |
| `unemployment.txt` | Unemployment benefits | 6 | 6867 | [Unemployment benefits](https://en.wikipedia.org/wiki/Unemployment_benefits) |
| `ada.txt` | Americans with Disabilities Act of 1990 | 5 | 7948 | [Americans with Disabilities Act of 1990](https://en.wikipedia.org/wiki/Americans_with_Disabilities_Act_of_1990) |
| `adea.txt` | Age Discrimination in Employment Act of 1967 | 6 | 4044 | [Age Discrimination in Employment Act of 1967](https://en.wikipedia.org/wiki/Age_Discrimination_in_Employment_Act_of_1967) |
| `nlra.txt` | National Labor Relations Act of 1935 | 6 | 8073 | [National Labor Relations Act of 1935](https://en.wikipedia.org/wiki/National_Labor_Relations_Act_of_1935) |
| `benefits.txt` | Employee benefits | 6 | 6584 | [Employee benefits](https://en.wikipedia.org/wiki/Employee_benefits) |
| `whistleblower.txt` | Whistleblower Protection Act | 4 | 6793 | [Whistleblower Protection Act](https://en.wikipedia.org/wiki/Whistleblower_Protection_Act) |
| `fica.txt` | Federal Insurance Contributions Act | 6 | 7576 | [Federal Insurance Contributions Act](https://en.wikipedia.org/wiki/Federal_Insurance_Contributions_Act) |

Requested titles that redirect are stored under the target article. `Paid time off` resolved to Annual leave.
