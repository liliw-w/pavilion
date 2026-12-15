# Pavilion

[Open the library](https://liliw-w.github.io/pavilion/) · [Refresh history](https://github.com/liliw-w/pavilion/actions/workflows/refresh.yml)

The static site in `docs/` covers Perturbation, Regulatory Genomics and Single-cell. Visitors can browse without an account. Guest bookmarks, likes and notes stay in this browser. Sign in with Google to sync them across devices using Cloud Firestore. Select **Merge browser records** in the account menu to move existing guest records to the displayed account. Multiple notes are combined on import. Wait for **Synced** before leaving. Offline edits are held in memory until reconnection. If two devices edit the same field, the last accepted change wins.

Google handles sign-in. The account menu displays your email and avatar. The database stores paper IDs, likes, bookmarks and note text under your Firebase user ID in the US. Other readers cannot access your records through the app. Project administrators can access stored information. Signing out returns to guest mode. Personalized ranking runs in your browser and excludes Foundations likes. GitHub Actions never reads your library.

The public Firebase web configuration in `docs/account.js` identifies the app. Access is enforced by `firestore.rules`, deployed separately through Firebase. Test those rules in the Firestore emulator before publishing any changes. The **Test private libraries** workflow uses only synthetic accounts.

## Publication schedule

All times follow America/New_York, including daylight saving time. GitHub may queue a run before it starts. The last successful issue remains online while a new one builds.

- Every Monday at 8 AM, Last Week switches to the previous Monday through Sunday and refreshes citation snapshots for all sections. The search also covers the two preceding weeks.
- At 3 AM on the first of February through December, a backfill checks 90 days through the last completed issue. On January 8 it covers the previous calendar year through the latest issue, starting no earlier than 2026. A backfill preserves the weekly window and files each result by publication date.
- On the third of every month at 3 AM, a DOI audit checks OpenAlex and Europe PMC. Withdrawals and retractions disappear from recommendations but remain labeled in Saved. Corrections and expressions of concern carry notices. Coverage depends on indexed identifiers and metadata.
- Every December 14 at 9 AM, Foundations verifies existing entries against Europe PMC and evaluates new journal candidates in the screened archive. It keeps up to 50 active papers per field and preserves retired items for Saved.

### Foundations selection

Editorial records keep their 30/30/40 originality, influence and relevance ratings. Automated selections have a distinct label. Eligible papers need a verified PubMed record, at least three years since publication, a research score of 90 or above, at least 300 OpenAlex citations and an average of 60 per year. Reviews, missing abstracts and flagged records are excluded from discovery. The automatic score combines 40% research relevance with 30% each for log-scaled cumulative and annualized citations. The latter components saturate at 10^3.5 and 10^2.7 respectively. A combined score of 90 qualifies for the annual ranking. Corrections do not automatically disqualify existing papers. Retractions and expressions of concern suspend active placement. Citation counts measure attention and do not establish originality.

Weekly screening averages keyword relevance and the calibrated SPECTER2 percentile for each field. The highest score determines the primary field. Preprints must exceed 80. Published work must qualify for the field in [the journal list](docs/core-journals.csv) and pass its journal threshold. There is no weekly quota. Matching journal articles supersede drafts. The model uses fixed research queries and a frozen calibration sample independent of Foundations.

## Past Years

[Past Years](https://liliw-w.github.io/pavilion/#past-years) shows journal papers published from 2020 through 2025, ranked by Rising. Use the year filter to narrow the list or link directly to a year, e.g. [2020](https://liliw-w.github.io/pavilion/#2020). The year follows the first publication date indexed by Europe PMC, including online publication. Preprints are excluded.

Each archive uses the same six searches across four quarters, deduplication, hybrid scoring and field-specific journal policy. Weekly updates refresh citation metrics. To append another historical year through 2025, use the model environment from the refresh workflow and run `python archive_year.py YEAR`. Existing years are protected against replacement. Raw query results and model caches stay outside the published website.

## Operations

In **Actions → Refresh library → Run workflow**, select **test** to preview both jobs without committing. Choose **weekly**, **annual**, **audit** or **backfill** to rebuild and publish. An earlier issue cannot overwrite a newer one. The workflow checks file hashes for the document encoder, validates data and commits generated pages before calling **Publish Pages**. To redeploy the current files without refreshing, run **Publish Pages** directly.

Run `python3 update.py check` from the repository root for offline validation. The refresh workflow contains the Python environment and dependency versions. Keep the public repository free of credentials and private reading history.

## Citation sorting

Select **Citations ↓** to order the filtered library by cumulative OpenAlex citations. Annual archives stay within the selected year. **All sources** shows the number of papers per journal matching the other filters. Use a field tab to narrow the ranking. Ties use publication date and title. **For you** combines research fit (40%), SPECTER2 similarity to likes (40%), the frequency of the topic among likes (10%) and similarity to bookmarks (10%). Missing signals use research fit. A paper's own vote is excluded. Likes and bookmarks on Foundations never train the profile.

**Similar papers** shows five neighbors across years and Foundations, deduplicated by DOI. The browser fetches a public, versioned matrix on demand. It contains 768-dimensional SPECTER2 document embeddings computed from public titles and displayed excerpts, quantized to signed bytes. The screening model continues to use indexed abstracts. Account records are never part of the matrix.

The weekly build matches the displayed version by DOI, including arXiv DOIs. It never sums counts across versions. A missing match retains the last dated count for that DOI if available. Otherwise the paper sorts below zero-citation papers. A dash means the count is unavailable. OpenAlex indexing may lag publication. Foundations uses the same weekly OpenAlex metrics and OpenAlex publication dates. Its default Foundation rank still uses the annual editorial review with Europe PMC citation counts as a tie-breaker.

**Rising ↓** ranks papers by lifetime citations per month as of each paper's OpenAlex lookup. Elapsed days are divided by 30.436875 (365.2425 / 12), with a minimum denominator of one full month. Sorting uses the unrounded rate. For papers younger than one month, the monthly rate equals the cumulative count.


**Trending ↓** appears only when at least one paper in the filtered results has a valid rate. If the last eligible match is filtered out, the section returns to its default sort. Trending replaces the Rising column while selected. It measures net citation change per 30.436875 days using the oldest and newest available snapshots within a rolling 90-day window. At least seven days of observations are required. Counts can decrease after index corrections. Missing observations remain blank. The December 15, 2026 baseline uses actual dated counts. If a preprint is replaced, the new DOI starts its own history.
