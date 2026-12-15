# Pavilion

[Open the library](https://liliw-w.github.io/pavilion/) · [Refresh history](https://github.com/liliw-w/pavilion/actions/workflows/refresh.yml)

The static site in `docs/` covers Perturbation, Regulatory Genomics and Single-cell. Visitors can browse without an account. Guest bookmarks, likes and notes stay in this browser. Sign in with Google to sync them across devices using Cloud Firestore. Select **Merge browser records** in the account menu to move existing guest records to the displayed account. Multiple notes are combined on import. Wait for **Synced** before leaving. Offline edits are held in memory until reconnection. If two devices edit the same field, the last accepted change wins.

Google handles sign-in. The account menu displays your email and avatar. The database stores paper IDs, likes, bookmarks and note text under your Firebase user ID in the US. Other readers cannot access your records through the app. Project administrators can access stored information. Signing out returns to guest mode. Personalized ranking runs in your browser and excludes Foundations likes. GitHub Actions never reads your library.

The public Firebase web configuration in `docs/account.js` identifies the app. Access is enforced by `firestore.rules`, deployed separately through Firebase. Test those rules in the Firestore emulator before publishing any changes. The **Test private libraries** workflow uses only synthetic accounts.

## Publication schedule

All times follow America/New_York, including daylight saving time. GitHub may queue a run before it starts. The last successful issue remains online while a new one builds.

- Every Monday at 8 AM, Last Week switches to the previous Monday through Sunday. Papers outside the displayed week remain in their publication year. Europe PMC queries overlap the previous two weeks to pick up delayed indexing. arXiv failures produce a warning and the next run retries the overlap. Papers indexed later than the overlap can be missed.
- Every December 14 at 9 AM, Foundations checks the curated list against Europe PMC, refreshes citations and correction links, and ranks papers again. The three editorial ratings retain their 30/30/40 weights. Citations break ties. A missing record, DOI mismatch or detected retraction stops publication for review. Changes to the curated membership and ratings require editorial review.

Weekly screening averages keyword relevance and the calibrated SPECTER2 percentile for each field. The highest score determines the primary field. Preprints must exceed 80. Published work must qualify for the field in [the journal list](docs/core-journals.csv) and pass its journal threshold. There is no weekly quota. Matching journal articles supersede drafts. The model uses fixed research queries and a frozen calibration sample independent of Foundations.

## Past Years

[Past Years](https://liliw-w.github.io/pavilion/#past-years) shows journal papers published from 2020 through 2025, ranked by Rising. Use the year filter to narrow the list or link directly to a year, e.g. [2020](https://liliw-w.github.io/pavilion/#2020). The year follows the first publication date indexed by Europe PMC, including online publication. Preprints are excluded.

Each archive uses the same six searches across four quarters, deduplication, hybrid scoring and field-specific journal policy. Weekly updates refresh citation metrics. To append another historical year through 2025, use the model environment from the refresh workflow and run `python archive_year.py YEAR`. Existing years are protected against replacement. Raw query results and model caches stay outside the published website.

## Operations

In **Actions → Refresh library → Run workflow**, select **test** to preview both jobs without committing. Choose **weekly** or **annual** to rebuild and publish. An earlier issue cannot overwrite a newer one. The workflow checks file hashes for the document encoder, validates data and commits generated pages before calling **Publish Pages**. To redeploy the current files without refreshing, run **Publish Pages** directly.

Run `python3 update.py check` from the repository root for offline validation. The refresh workflow contains the Python environment and dependency versions. Keep the public repository free of credentials and private reading history.

## Citation sorting

Select **Citations ↓** to order the filtered library by cumulative OpenAlex citations. Annual archives stay within the selected year. **All sources** shows the number of papers per journal matching the other filters. Use a field tab to narrow the ranking. Ties use publication date and title. **For you** uses likes and then recency. Screening scores determine inclusion and primary field only.

The weekly build matches the displayed version by DOI, including arXiv DOIs. It never sums counts across versions. A missing match retains the last dated count for that DOI if available. Otherwise the paper sorts below zero-citation papers. A dash means the count is unavailable. OpenAlex indexing may lag publication. Foundations uses the same weekly OpenAlex metrics and OpenAlex publication dates. Its default Foundation rank still uses the annual editorial review with Europe PMC citation counts as a tie-breaker.

**Rising ↓** ranks papers by lifetime citations per month as of each paper's OpenAlex lookup. Elapsed days are divided by 30.436875 (365.2425 / 12), with a minimum denominator of one full month. Sorting uses the unrounded rate. For papers younger than one month, the monthly rate equals the cumulative count.
