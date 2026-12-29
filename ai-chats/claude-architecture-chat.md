> From: https://claude.ai/chat/de12eaef-327e-3a0e-9d0a-09b9d9fdad90

# you asked

message time: 2026-12-28 15:42:48

Hi Claude,
Before I start developing FilingLens AI, I want to discuss the technical feasibility and architecture in detail.
I have a project idea based on the challenges involved in understanding Indian company financial filings.
I want to build a platform where users can upload company financial PDFs, extract financial information, ask questions in natural language and receive answers supported by exact source-page evidence.
I have some initial technology preferences:

* React + TypeScript for frontend
* Python + FastAPI for backend
* Groq API for LLM integration
* PDF extraction and OCR
* RAG for document-based question answering
* Python for financial calculations and unit normalization

I don't want to start coding yet. First, I want your honest technical assessment.
Please help me understand the following:
1. Technical feasibility

* Can this product actually work reliably with real Indian company financial reports?
* What are the biggest technical limitations?
* Which parts can be automated, and which need validation?

2. Real-time data availability
This is particularly important to me.

* Can we retrieve actual company financial filings from publicly available sources?
* Are there official APIs or reliable data sources for Indian company filings?
* Can users search for a company and retrieve its latest available financial documents automatically?
* Can we access real filing data rather than relying only on sample PDFs?
* Are there legal, authentication, rate-limit or access restrictions?
* If automatic retrieval is not possible, what is the most practical alternative?

Please clearly distinguish between:

* Live data retrieval
* Periodically updated data
* User-uploaded documents
* Sample or synthetic data

I don't want to claim that the application provides real-time company data if it actually uses static documents.
3. Recommended architecture
Explain the complete system architecture and data flow, including document ingestion, OCR, table extraction, financial normalization, retrieval, Groq integration and evidence verification.
4. Financial accuracy
How can we correctly extract financial values, understand lakhs and crores, handle footnotes and preserve page-level evidence?
5. AI reliability
How can we prevent hallucinations and ensure every financial answer is supported by actual extracted evidence?
6. Technology decisions
Review my proposed technology stack. Recommend alternatives only when there is a clear technical benefit.
7. Development roadmap
Separate the project into:

* Essential MVP features
* Advanced features
* Features that should be postponed

8. Real-world evaluation
How can I demonstrate that this is a genuinely working product rather than a UI demo? Suggest practical tests using real publicly available company filings.
Please be honest about what is achievable for a student-built project. Don't exaggerate capabilities or invent API availability.
I want to discuss the architecture and make informed technical decisions before development begins. Let's take this one topic at a time.

---

# claude response

I'll start with topic 1, but first I'm checking two facts that affect feasibility: what structured filing data Indian exchanges publish, and Groq's current limits.

## 1. Technical feasibility

**Yes, this is feasible as a student project if you narrow the scope.** A tool that reliably answers any question about any Indian filing is not realistic. One that handles a defined set of metrics for non-financial companies, shows the source page, and says "I couldn't verify this" is.

### Biggest limitations

- **Tables are the hardest part.** Merged headers, tables that run across pages, "current vs previous year" columns and standalone vs consolidated statements can produce a real number with the wrong meaning. This is a bigger risk than the LLM inventing figures.
- **Scans.** Quarterly results are often scanned, signed pages. OCR can misread a digit, drop a minus sign or lose the brackets that mark a negative.
- **Context lives elsewhere.** The unit ("₹ in lakhs") may appear only in a header, and a footnote pages away may qualify the figure.
- **Sector differences.** Banks, NBFCs and insurers report differently, so I'd leave them out at first.
- **LLM quota.** Third-party listings put Groq's free plan at about 8,000 tokens per minute and 200,000 per day for its main text models. At roughly 5,000 tokens a question, that is about one question a minute and 40 a day. Check the [limits page in your account](https://console.groq.com/settings/limits), as these change.

### Automation vs validation

| Task | Automate? | How to validate |
|---|---|---|
| Text from digital PDFs | Yes | Spot checks |
| OCR on scans | Partly | Arithmetic checks, user review |
| Table extraction | Partly | Totals must add up, the balance sheet must balance |
| Unit conversion and ratios | Yes, in Python | Unit tests; confirm the detected unit |
| Mapping labels to standard metrics | Partly | Reviewed synonym list |
| Explaining why something changed | Drafted by the LLM | Must cite the passage that says so |

Arithmetic checks catch many errors, but not all. A value taken from the wrong year's column can still add up perfectly.

### Something that helps you a lot

Listed companies file results not only as PDFs but also in **XBRL**, a machine-readable format, under SEBI's "Integrated Filing – Financial". This gives you an independent answer key: extract a figure from the PDF, then compare it with the XBRL value. You can measure accuracy on real filings instead of just claiming it. XBRL won't cover everything, particularly narrative notes and management commentary.

### Early answer on real-time data

Real filings are publicly accessible, but **I found no official, free developer API for them**. A recent [developer write-up](https://dev.to/datadaemon/is-there-an-nse-api-for-quarterly-results-revenue-profit-and-eps-of-indian-companies-as-json-from-3j2o) says the same of NSE and describes using its website's endpoints. Those are a different thing from a supported API: they can change or block you, and NSE's terms of use apply. So design **user upload as the core path** and treat automatic retrieval as an optional add-on until we've examined it properly.

### My recommended starting scope

- 5 to 10 non-financial companies
- Consolidated results first
- About 10 to 15 metrics (revenue, profit, EPS, borrowings and so on)
- Every value stored with its page, table position, period and unit

Next is topic 2, data availability, where I'd go through the sources, their access terms and what you can honestly call "live". **Are you mainly interested in quarterly results or full annual reports?** It changes both the data sources and how hard extraction will be.

---

# you asked

message time: 2026-12-28 15:52:48

I want to support both quarterly results and full annual reports.
However, I want to prioritize annual reports first because they contain more complete financial statements, notes and supporting information. Once the annual report workflow is reliable, I want to extend the system to quarterly results.
I have already started implementing the project based on our initial architecture, so I want to continue our discussion as a technical feasibility and research discussion rather than starting implementation again.
For the next topic, I want to investigate Indian financial filing data sources in detail.
Please cover:

1. MCA: Public access to annual returns and financial statements, document availability, fees, authentication and restrictions.
2. BSE: Annual reports, quarterly results, XBRL filings and downloadable documents.
3. NSE: Financial results, annual reports, corporate announcements and available data access methods.
4. SEBI: Regulations and filing requirements relevant to financial disclosures.
5. XBRL: How to obtain and parse structured financial data, and whether it can be used to validate figures extracted from PDFs.
6. Excel and CSV: Whether companies publish downloadable financial statements in spreadsheet formats.

For each source, distinguish:

* Official supported APIs.
* Public website downloads.
* Authenticated portal access.
* Unofficial website endpoints.
* Paid third-party APIs.

For every source, explain:

* Whether access is currently available.
* Whether automated retrieval is permitted.
* Authentication requirements.
* Fees or rate limits, if documented.
* Whether historical filings are available.
* Whether the source is suitable for a student project.

I also want your recommendation for a practical data strategy:

* User-uploaded annual reports.
* Quarterly results.
* XBRL-based financial validation.
* Optional company filing discovery.

Please use official documentation wherever possible, distinguish confirmed facts from assumptions, and do not recommend scraping methods that violate website terms or access restrictions.
At the end, recommend a realistic data architecture that we can integrate into the existing FilingLens AI project without redesigning the entire application.

---

# claude response

I'll work from official pages first: terms of use and fee documents for each source, then the filing rules.

**The main finding:** you can read real filings, but I found no free, official API for fetching them, and NSE and BSE both restrict automated collection. Build around files that a person downloads and uploads.

This also **changes my earlier suggestion**: automatic retrieval through NSE's website endpoints should be ruled out, not left as an optional add-on.

## Access at a glance

| Source | Official free API | Manual public download | Login | Automated scraping | Paid official data |
|---|---|---|---|---|---|
| MCA | None found for filings | Paid documents | Yes | Not advised | Not found |
| BSE | None found | Yes | No for public pages | Needs written consent | Yes |
| NSE | None found | Yes | No for public pages | Prohibited | Yes |
| SEBI | Not a company data source | Regulations | No | Not checked | No |
| Company websites | None assumed | Usually | Usually no | Varies by site | No |

## 1. MCA
- **What's there:** annual returns (MGT-7) and financial statements (AOC-4) with attachments, including past years that were filed.
- **Access:** free registered login, CAPTCHAs, and a fee of ₹100 per inspection of a company. This comes from secondary sources citing the 2014 fee rules.
- **Restrictions:** MCA's own policy says its searchable databases are not intended to be a source for bulk downloads.
- **Open data:** data.gov.in offers company master data (name, CIN, status, capital) through an API with a free key. It has no financial statements.
- **Verdict:** use it for company identity, not as your main document source.

## 2. BSE
- **What's there:** annual reports, results, announcements and XBRL filings.
- **Terms:** no systematic or automated collection without our express written consent. Its disclaimer also prohibits redistributing site content.
- **Paid:** end-of-day corporate data, including results, available for EOD subscription. I found no public price.
- **Verdict:** good for manual downloads.

## 3. NSE
- **What's there:** results, annual reports, announcements, XBRL files and [taxonomies](https://www.nseindia.in/static/companies-listing/xbrl-information).
- **Terms:** automated data collection, including scraping, is prohibited.
- **RSS:** NSE publishes feeds, but I haven't confirmed that the terms allow your app to consume them. Ask NSE before relying on them.
- **Paid:** a developer article reports the corporate data end-of-day file at INR 500,000 a year, which is out of reach for a student.
- **Verdict:** good for manual downloads.

## 4. SEBI (the rules, under the LODR Regulations)
- **Regulation 33:** quarterly results within 45 days, and audited annual results within 60.
- **Regulation 34:** the annual report goes to the exchange and company website on or before commencement of dispatch to shareholders.
- **Regulation 46:** listed companies must keep results and annual reports on their websites.

These summaries are from secondary sources. Verify them against [SEBI's text amended to 15 October 2026](https://www.sebi.gov.in/sebi_data/attachdocs/oct-2026/1792664915776.pdf).

## 5. XBRL
- **Get it:** download manually from the NSE or BSE filing pages.
- **Parse it:** use Arelle, or `lxml` for a small fixed set of fields. Smaller India-specific packages exist on PyPI, but I haven't tested them.
- **For annual reports:** the March-quarter integrated filing should carry full-year figures, balance sheet and cash flow. Confirm this on your pilot companies.
- **Coverage:** the current integrated format starts around the March 2025 quarter. Older periods use different formats.
- **Limits:** it validates tagged numbers, not most notes or explanations. Both files come from the company, so a match confirms your extraction, not the accounting.

MCA also receives annual financial statements in XBRL from certain classes of companies, but I wouldn't depend on obtaining those.

## 6. Excel and CSV
Availability is inconsistent, and I found no requirement to publish spreadsheets. TCS, for example, offers a [data sheet and fact sheets](https://www.tcs.com/investor-relations/financial-statements), with the versions I saw in PDF. Treat Excel as a bonus input.

**Third-party APIs** exist, but check where their data comes from and what their licence allows. They usually can't give you the source page, which is your core feature.

## Recommended data strategy
1. **Annual reports:** user uploads the PDF.
2. **Validation:** user optionally uploads the matching XBRL file.
3. **Quarterly results:** same pipeline, with a different document type.
4. **Discovery:** a small hand-maintained list of companies with links to their investor pages. No crawling.

## Fitting it into your project

```
PDF upload ──► your existing pipeline ──► extracted facts ─┐
XBRL upload ─► XBRL parser ─────────────► reference facts ─┼─► validator
                                                           ▼
                              matched / mismatch / not checked
```

This adds a parser, a validator and a few fields:

- **Document:** company ID, financial year, document type, source URL, download date, file hash
- **Fact:** standalone or consolidated, period, original unit, value in rupees, page, validation status

Match on company, period, basis and metric, allowing for the PDF's rounding. Never silently overwrite a PDF value with the XBRL one.

In the interface, say **"user-uploaded filing"**, not "live data". Label any made-up test files "synthetic". Keep downloaded filings out of your public GitHub repo and commit a list of links instead.

I haven't seen your code, so I'm assuming upload and extraction are separate steps. **How does your current pipeline store an extracted value?** That determines how small this change can be.

---

# you asked

message time: 2026-12-28 15:58:41

That makes sense. I agree with your revised recommendation.
Let's use user-uploaded financial documents as the primary data source. We will not implement automated NSE/BSE scraping or depend on unofficial website endpoints.
I want to make the following decisions for FilingLens AI:

1. Annual report PDF upload as the primary workflow.
2. Quarterly financial results as an additional document type.
3. Excel (.xlsx, .xls) and CSV upload support.
4. Optional XBRL upload for independent structured-data comparison.
5. A manually maintained company directory containing company names and links to official investor-relations pages.
6. No automatic collection from restricted exchange websites.
7. No dependency on paid third-party financial APIs.

I have already started implementing FilingLens AI, so I don't want to redesign the existing architecture unnecessarily.
I want your help with the next technical decision:
How should we structure the extracted financial facts so that PDF, Excel and XBRL documents can share one common financial data model?
Please design a practical schema covering:

* Company identification
* Financial year and reporting period
* Standalone versus consolidated reporting
* Financial metric
* Original value and unit
* Normalized INR value
* Source document
* PDF page number
* Excel worksheet and cell reference
* XBRL concept and context reference
* Extraction method
* Validation status
* Confidence or review status

Also explain:

1. How to match equivalent financial facts across PDF, Excel and XBRL.
2. How to handle rounding differences.
3. How to detect conflicting values.
4. How to preserve the original extracted values.
5. How to show matched, mismatched and not-checked results in the UI.
6. Which parts should be implemented now and which can be postponed.

Please provide a practical schema and implementation recommendations that can be integrated into the existing FilingLens AI architecture.
Don't generate application code yet. I want to finalize the data model first.

---

# claude response

Use one common **fact** record for all formats, with format-specific location details attached. Keep three things separate: **what was read**, **how you normalised it** and **what you concluded about it**.

## Schema

**Company**

| Field | Notes |
|---|---|
| `company_id` | Your own ID, the key everything else uses |
| `legal_name`, `cin`, `isin` | CIN and ISIN help confirm an upload belongs to this company |
| `nse_symbol`, `bse_code`, `ir_url` | Optional |

**Document**

| Field | Notes |
|---|---|
| `document_id`, `company_id` | |
| `doc_type` | annual_report, quarterly_result, spreadsheet, xbrl |
| `financial_year_end` | A date, so you don't assume every year ends in March |
| `file_name`, `file_hash`, `uploaded_at`, `source_url` | Hash detects duplicates; URL is optional |
| `parser_version` | Tells you which facts to re-extract after a fix |

**Metric** (a small catalogue you maintain)

| Field | Notes |
|---|---|
| `metric_code` | e.g. `revenue_from_operations` |
| `display_name`, `synonyms`, `xbrl_concepts` | Reviewed mappings |
| `value_type` | money, per_share, count, ratio |
| `period_type` | duration or instant |

**Fact**

| Group | Fields |
|---|---|
| Identity | `fact_id`, `document_id`, `company_id`, `metric_code` (empty if unmapped) |
| Period | `period_start` (empty for balance sheet items), `period_end` |
| Basis | standalone, consolidated or unknown; `segment` (empty means whole company) |
| As read | `raw_label`, `raw_value`, `raw_unit` |
| Normalised | `value`, `currency`, `scale_factor`, `resolution` |
| Location | `location` (details below) |
| Trust | `extraction_method`, `quality_flags`, `review_status` |

`location` depends on the source:

- **PDF:** page index, printed page number, table, row label, column header, bounding box
- **Excel/CSV:** sheet, cell (row and column for CSV), row and column headers, formula if any
- **XBRL:** concept with namespace, `contextRef`, `unitRef`, `decimals`, dimensions

**Comparison**

| Field | Notes |
|---|---|
| `fact_a_id`, `fact_b_id` | |
| `status` | matched, mismatch, not_checked |
| `reason` | e.g. within_rounding, scale_suspected, no_counterpart, basis_unknown |
| `difference`, `tolerance`, `rule_version`, `checked_at` | |

## Normalisation rules

- Store numbers as decimals (`Decimal` in Python, `NUMERIC` in the database), never floats.
- Scale only money: lakh = 100,000, million = 1,000,000, crore = 10,000,000. EPS, share counts and ratios keep their own units, so "value in INR" doesn't apply to all of them.
- `raw_value` is the exact text, such as `(1,234.56)`. Keep its brackets and commas.
- Set a sign convention per metric. XBRL may tag an outflow as a positive "payment" where the PDF shows brackets.

## 1. Matching facts

Require the same company, metric, basis, segment, period start and period end. The start date matters because a March-quarter figure and a full-year figure share an end date.

Use fuzzy matching only to *suggest* a label-to-metric mapping, never to match facts. Keep near-neighbours as separate metrics, such as total profit and profit attributable to owners.

For XBRL, read the dates from the context itself rather than guessing from its ID.

## 2. Rounding

`resolution` is the size of the last displayed digit in base units. Treat two values as matching if:

`|A − B| ≤ (resolution A + resolution B) / 2`

For example, a PDF shows ₹1,234.56 crore, so its resolution is ₹1,00,000. If XBRL has ₹12,34,56,12,000 and is exact to the rupee, the difference is ₹12,000 against a tolerance of about ₹50,000. That is a match.

For XBRL, derive resolution from `decimals`, but flag implausible settings. Avoid percentage tolerances, since 0.5% of a large company's revenue can hide a real error.

## 3. Conflicts

Check between documents, within one document (statement vs note) and arithmetically (totals and the balance sheet).

A ratio near 10 or 100 suggests a unit error, and equal values with opposite signs suggest a sign error. A later annual report may show a **restated** prior year, so label that difference "possibly restated" for review.

## 4. Preserving originals

Never edit an extracted fact. A user correction creates a new fact that points to the old one through `supersedes_fact_id`, with who changed it, when and why. Re-running the parser also adds new records.

## 5. UI

| State | Display | Wording |
|---|---|---|
| Matched | Green | "Agrees with XBRL" |
| Mismatch | Red | Both values, difference, both locations |
| Not checked | Grey | The reason, e.g. "No XBRL uploaded" |

Show review status separately (unreviewed, confirmed, corrected). Avoid a percentage confidence score, especially one reported by the LLM. Specific flags such as `ocr_used` or `unit_inferred` are more useful.

One caution on **Excel**: if the user built it from the PDF, agreement is not independent confirmation. Ask where it came from and show that.

## 6. Now or later

**Now**
- The tables above, for PDF facts first
- About 10 to 15 metrics
- Unit normalisation, rounding and arithmetic checks
- XBRL comparison for those metrics

**Next**
- `.xlsx` and CSV, asking the user to confirm unit, period and basis
- Quarterly results
- The correction screen (include the `supersedes_fact_id` field now)

**Later**
- `.xls`, which needs a different reader from `.xlsx`
- Segments, restatement tracking and automatic mapping suggestions

To fit this into your code, keep your current extractors and add an adapter that converts their output into `Fact` records. If you share your current models or table definitions, I can map them field by field.

---

# you asked

message time: 2026-12-28 16:01:05

Thanks. This gives me a clear direction for the project.
Before we close this architecture discussion, please prepare a final implementation handoff with:

1. The approved common Company, Document, Metric, Fact and Comparison data model.
2. The essential fields that must be implemented now versus fields that can remain optional.
3. The recommended database relationships and constraints.
4. The exact PDF-first implementation scope, including the initial 10–15 financial metrics.
5. The unit normalisation, rounding and arithmetic validation rules.
6. The adapter design for converting existing PDF extractor outputs into common Fact records.
7. The migration considerations to avoid breaking the existing application.
8. A practical acceptance checklist to verify that the implementation is working correctly.

Keep the original extracted values immutable. Separate extraction, normalisation and validation. Do not introduce unnecessary features or redesign the entire architecture.
Please provide the final handoff as a concise technical specification, not application code. Clearly identify assumptions and unresolved decisions rather than inventing answers.
This will be the final architecture document for this project. Thank you.

---

# claude response

I'll put the final specification into a doc you can keep alongside your project.

Your implementation handoff is in the doc, covering all eight items, with assumptions and open decisions marked.

I made a few refinements to the model we discussed, so check them before treating it as approved:

- **Review is now its own table**, so Fact records never need editing after they're created.
- **Each fact records its extraction run**, so results from different parser versions stay separate.
- **Comparison has extra fields for arithmetic checks**, because a total involves more than two facts.

Before creating any tables, check what your extractor outputs today, especially whether it keeps the **original value text and page number**. If it keeps only parsed numbers, fix that first.

Good luck with FilingLens AI. You've set it up sensibly by making every answer traceable to its source.

📦 **Files delivered** · 2026-12-28 16:02
- 📎 **[Artifact](https://claude.ai/artifact/AWMgqDYdogMpjyRdLbvX3u)** · Artifact · New

---
Powered by [AI Exporter](https://saveai.net)
