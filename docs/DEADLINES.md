# Conference deadlines

The deadlines page (`deadlines.html`) shows abstract, paper, rebuttal and decision dates for the conferences that appear in the thematic collection: the 17 conferences with a systematic title screen (the original 15 plus AISTATS and UAI) and 10 further venues, 27 in total.

## Source and limits

Dates are copied from [ccfddl/ccf-deadlines](https://github.com/ccfddl/ccf-deadlines), a community-maintained list under the MIT licence. They are not checked edition by edition against the calls for papers, so the official link stored with every edition is the authority. Editions that the source has not listed yet are absent, and dates the source marks `TBD` are shown as “to be announced”.

## Empty cells in the venue × year table

The table starts at the first year for which at least half of the venues have an edition in the source (2021 in the December 2026 snapshot; the source lists almost no 2020 editions). A cell without a date names the reason:

| Label | Meaning |
| --- | --- |
| To be announced, with “Projected …” | The conference has not published dates for this edition yet. The month is projected from the paper deadlines of up to three previous editions: when they fall within three months of one another the range is shown, otherwise the latest edition's month. Venues with more than two rounds get no projection. The projection is not an official date. |
| Biennial | ICCV is held in odd years and ECCV in even years (`cycle` in `data/deadline-scope.json`). |
| Not yet founded | The year is before the first edition (`first_edition`; COLM started in 2024). |
| Not in source | A past edition that the source does not list. Check the conference website. |

Rebuttal and decision dates are shown only for the rounds where the source records them (22 of 315 rounds in the December 2026 snapshot); the page says so when these dates are switched on.

Journals are listed with their official links only. No per-journal submission policy or special-issue deadline is recorded.

## Files

| File | Contents |
| --- | --- |
| `data/deadline-scope.json` | The tracked venues: display name, area, whether the venue's paper lists were screened systematically, and its file in the source repository |
| `data/deadlines.json` | The snapshot: source commit, retrieval time and, per venue, every edition with its official link, time zone, conference dates and rounds |
| `scripts/collect-deadlines.mjs` | The collector |
| `web/deadline-utils.js`, `web/deadlines.js` | Page logic |

Each round keeps the published wall-clock time (`local`), the edition's time zone and the same instant in UTC (`utc`). `AoE` is UTC−12; named zones such as `PT` follow daylight saving. A date without a published time is stored with `local: null` and the source text in `note`.

## Refreshing

```bash
npm run deadlines:collect -- --dry-run
npm run deadlines:collect
npm test
```

The collector resolves the current source commit, reads only the files named in the scope, and prints the editions that were added or changed. It stops without writing when a request fails, a file cannot be parsed, a time zone cannot be resolved, or an edition that is in the current snapshot is missing from the source. Pass `--allow-removals` after checking such a removal by hand. A successful run also rewrites `data/MANIFEST.sha256`.

To track another conference, add it to `data/deadline-scope.json` with its file path in the source repository and run the collector.

## Automation

No scheduled job is enabled. The collector is written so that one can be added later: it needs no credentials, pins the source commit, never overwrites data on failure, and reports its changes as JSON. A scheduled workflow would run the collector and the tests and open a pull request when `data/deadlines.json` changes, so that a person reviews the dates before the site is rebuilt.
