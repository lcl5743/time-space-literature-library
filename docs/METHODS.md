# Collection methods

## Thematic collection

The time-series/spatiotemporal collection combines a retained source spreadsheet, article indexes, official conference listings, publisher metadata and supplementary discovery sources. Conference/year coverage is stored with the dataset. Title screening covers the declared 2010–2026 conference range; this is not a claim of exhaustive abstract-level screening or verified acceptance for every candidate.

Official conference and publisher pages take precedence for publication status. Crossref, arXiv and other bibliographic sources supply metadata and links. Missing or conflicting information remains explicit. Original abstracts and source pointers are retained independently of generated overviews.

### Source article updates

New articles in the retained article index are read in a browser session and their numbered entries are parsed mechanically. A listed paper is added with official metadata when the article links an official record and the titles match after normalization; otherwise it stays a title-level candidate with the article as its only evidence. Submissions under review are labelled as such, and no authors, abstracts or review scores are inferred for them.

### Key-paper checks

Reading lists and survey reference lists are compared with the collection by normalized title. A missing paper is added only when a bibliographic source returns the same title: a Crossref record for a publisher DOI, an official proceedings or conference listing, the journal collection, or the arXiv record. Venue and year come from that source, not from the list. Abstracts are taken from the publisher deposit, the official page or the arXiv version, and the evidence names which. A paper that no source confirms is left out.

### Venue screens

`scripts/screen-venues.py` screens AISTATS, UAI and TMLR against their complete official paper lists with the title pattern of the original conference screen: PMLR volume pages for AISTATS and for UAI from 2019, the official UAI pages for 2011 and 2013–2018, and the TMLR accepted-paper directory held in the journal collection. A title match is added when no record has the same normalized title; a close title (similarity ≥ 0.9) of the same venue and year ±1 is reported as a near-duplicate instead. Abstracts come from the official paper page, or from the arXiv version only when the arXiv title is identical. Each venue-year gets a coverage row with the list size and match counts. Without `--write` the script is a dry run. The TMLR list combines the journal collection with the current official directory, so papers accepted after the journal cutoff are screened as well.

`scripts/screen-crossref.py` screens proceedings that the publisher has registered with Crossref but DBLP has not indexed yet (CIKM 2026 and SDM 2026 in December 2026). It walks the complete Crossref listing bounded by DOI prefix, record type and publication dates, keeps the works whose container title is exactly the proceedings title, and applies the same title pattern and duplicate rules. The script stops without writing when the listing is shorter than a plausible proceedings size or the walk ends early.

### Record verification

`scripts/verify-records.py` checks records against official sources in three passes and upgrades a record to “正式来源已核验 / 正式会议与年份已核验” only when title, venue and year agree:

1. Official proceedings listings, matched by exact normalized title: NeurIPS (papers.nips.cc), ICLR (proceedings.iclr.cc), ICML (PMLR), CVPR and ICCV (CVF Open Access) and ECCV (ECVA).
2. Crossref metadata for records with a DOI. The title must agree (normalized, or a similarity of at least 0.95 for long titles), and the container title or event name must name the venue. The conference year is read from the event name (ACM), the volume (AAAI), the DOI (IJCAI, ACL Anthology) or the container title (ECCV, ICDE, SDM, ICDM); otherwise the publication year must be within one year.
3. A Crossref title search, restricted to the venue's DOI prefix, for records without a DOI. Only an identical normalized title is accepted, and the DOI is then added.

Crossref often splits ACM titles into a title and a subtitle; either part, or both together, may match. Corrections are made only where the source is unambiguous, and each one is noted in the record's `conflicts` with the old value:

- Year: when the official listing or the publisher gives a conference year one year away from the record (for example ECCV 2024 papers that DBLP dates by their 2025 publication).
- DOI: when the stored DOI does not resolve or belongs to another paper, and a Crossref title search in the venue's DOI prefix returns the identical title.
- Venue: when the record's own DOI belongs to the proceedings of exactly one other tracked venue, for records from third-party lists only.

Records that are already marked as formally verified are not changed; disagreements with them, and every title, venue or year disagreement that the script cannot settle, are listed in `cache/venues/verify-report.json`. Submissions under review are never upgraded, and records marked “含冲突” stay for manual review.

## Conference deadlines

Deadlines are copied from the community-maintained ccfddl/ccf-deadlines list at one pinned commit and are not checked edition by edition. See [DEADLINES.md](DEADLINES.md).

## Journal collection

The scope file contains 49 requested journals and three marked supplements. All subjects are retained, including in the four core statistics journals.

- Crossref inventories use journal ISSNs, `type:journal-article` and publication-date filters from 2010-01-01 through 2026-10-25. Journal identity is checked before pagination. Unique DOIs are reconciled against the returned total.
- JMLR uses linked official volume directories because its Crossref query returned no records. Only the volumes available in the retrieved index are asserted enumerated; 2026 coverage remains unconfirmed.
- TMLR uses its official accepted-paper directory because the Crossref ISSN lookup was unavailable. An OpenReview supplement returned HTTP 403; no submissions were inferred to be accepted.
- Missing abstracts in the core four are supplemented from OpenAlex only after matching the journal, DOI and normalized title. Existing abstracts are not overwritten.

Request URLs, result counts, source hashes and dates are retained in the per-journal coverage records. Database pagination completion is distinct from publisher issue-by-issue reconciliation. Zero returned records do not establish that a journal published no articles that year.

## Record identity and topic labels

DOIs and official IDs are preferred over titles. DOI-less publisher entries use canonical article URLs. Similar titles alone are insufficient grounds to merge works, and substantive journal extensions should remain separately identifiable.

Time-series, spatial, spatiotemporal, causal and broader statistical tags use explicit title/abstract keyword rules. They are navigation aids. They do not establish causal identification, methodological validity, research quality or relevance to a particular proposal.

## Sources

- [Crossref metadata retrieval](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)
- [JMLR paper directory](https://jmlr.org/papers/)
- [TMLR accepted papers](https://jmlr.org/tmlr/papers/)
- [OpenAlex](https://openalex.org/)
- [Paper-Notes discovery index](https://github.com/zhaoyang97/Paper-Notes)
- [ACL Anthology metadata](https://github.com/acl-org/acl-anthology)
- [ccfddl/ccf-deadlines](https://github.com/ccfddl/ccf-deadlines)

Individual records retain the specific paper and evidence URLs used for their fields.
