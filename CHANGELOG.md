# Changelog

## Unreleased

- Saving the organisation page keeps a country whose national section is no longer offered, instead of replacing it with EU. The banner that names that country is translated.
- The country picker lists only a country whose citations pass the reference check, and saving any other country is rejected. When a saved country no longer passes, the organisation, report, incident and deadline pages say its national section is unavailable.
- A verified citation in a country file needs an evidence quote and the text it was checked against, both when the file is loaded and when the country is offered. The catalogue and the scope rules already used that load-time check.
- The reference check for a bundled country is cached with the loaded file, and the dashboard runs it once.
- The 0.4.2 note on HU-0311 and PL-0361 now says those rows record source websites that failed to load, not blocked data citations.
- The package version is checked against the version in pyproject.toml.
- drafts/ in .gitignore sits below the local secrets and database entries.

## 0.4.2 - 2026-11-28

- Security: Docker Compose now binds to localhost by default. Set NIS2_BIND to expose it.
- Every legal citation (EU, SK, CZ, HU, PL) was checked against official texts. Evidence is in docs/verification/claims.csv. Corrected: EU 61, SK 9, CZ 6, HU 36, PL 14. Removed: HU 1, PL 2. HU-0311 and PL-0361 are source websites that failed to load during verification, not data citations.
- NIS2_EXPERIMENTAL_COUNTRIES lists countries that may be loaded with blocked citations. Any other country is offered only when its citations are verified.
- The long README sections now live in docs/operations.md, docs/sso.md, docs/ciso-assistant.md and docs/jurisdictions/README.md.

## 0.4.1

- Security fix. Before this release, anyone who could reach `/setup` on a fresh install with no administrator could create the first admin account and take over the instance. Installs from v0.4.0 and earlier should update before `/setup` is reachable by anyone else.
- First-run setup now needs a one-time token. A generated token is printed once to the logs (`docker logs nis2check`), or you can set `NIS2CHECK_SETUP_TOKEN`. Only a hash is stored. A missing or wrong token returns 404 and creates nothing. The token stops working once an admin exists, including an admin created from the command line.

## 0.4.0

- A country on the organisation (EU, Slovakia, Czechia, Hungary or Poland) shows the national provision next to each NIS2 article. EU leaves the Directive text as it was.
- Slovakia and Czechia use Act No. 69/2018 Coll. and Act No. 264/2025 Coll. A citation is marked unverified unless the paragraph was read in the official consolidated text. Hungary and Poland are unverified throughout.
- National obligations that the Directive does not state as their own article are extra questions. Slovakia can export a working self-assessment for an NBU filing. That export is not an official form.
- Incident pages use the national reporting channel. A national deadline that is still ahead is listed on the dashboard and in the report.
- Screen labels and report headings are available in English, Slovak, Czech, Hungarian and Polish. The language follows the country unless a user picks another one.
- The report and the Slovak working paper say the tool is a self-assessment, not a certified audit, and that national citations have to be checked against the official text.

## 0.3.0

- Add a DORA question set for the five pillars of Regulation (EU) 2022/2554 (ICT risk management, incident management and reporting, resilience testing, ICT third-party risk, information sharing). Each question cites the article it is about. The wording is original.
- An assessment can cover NIS2, DORA, or both. Scoring, evidence and the report use the same engine. Turning a framework off keeps its answers.
- The organisation page, the assessment and the report note that DORA is lex specialis to NIS2 for financial entities, and that the size and sector check does not decide whether DORA applies.
- Export an assessment for CISO Assistant: a library YAML per selected framework and a compliance-assessment CSV of the answers. See the README.
- The tests workflow declares `permissions: contents: read`.

## 0.2.0

- Self-hosted NIS2 gap assessment: questionnaire, evidence, threat-informed weights and reports.
