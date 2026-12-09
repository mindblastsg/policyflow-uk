# Source registry v0.1

PolicyFlow should prefer official, canonical and machine-readable sources wherever available.

Public accessibility does not imply a licence to copy or republish. The licence below is the one to apply before a collector persists or redistributes material from that source. Prefer canonical URLs, hashes and reproducible retrieval over mirroring document text.

## Live ingest priority

FCA automated access is pending written permission. Clause 4.8 of the [FCA legal terms](https://www.fca.org.uk/legal) requires that consent before an automated client accesses fca.org.uk. `policyflow ingest fca` does not make a network request unless `--i-have-fca-permission` is set, and tests and CI must not contact fca.org.uk.

The live-ingest priority is:

- legislation.gov.uk
- GOV.UK
- the UK Parliament APIs

## Initial priority sources

### Financial Conduct Authority

- Publications: `https://www.fca.org.uk/publications`
- News and speeches: `https://www.fca.org.uk/news`
- Handbook: `https://www.handbook.fca.org.uk/`
- Financial Services Register: `https://register.fca.org.uk/`
- Terms: `https://www.fca.org.uk/legal`

Licence:

- FCA Handbook content can be reproduced and adapted under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/), together with the Handbook terms on the FCA legal page.
- FCA content outside the Handbook needs the FCA's permission to republish. PolicyFlow may link to it and store a short listing title. It must not copy publication bodies, news pages or Register records into this repository.
- The publications collector, when a live fetch is explicitly permitted, reads `https://www.fca.org.uk/robots.txt` first. For `User-agent: *` that file disallows query-string URLs (`Disallow: /*?`). The collector refuses those URLs, identifies itself, and waits at least one second between requests to `fca.org.uk` (longer if `Crawl-delay` is set). It fetches the path-only publications index and does not download publication pages.
- FCA automated access is pending written permission. Clause 4.8 requires prior written consent for automated access. `policyflow ingest fca` prints that reason and sends no request unless `--i-have-fca-permission` is passed. CI runs the parser and robots checks against fixtures only.

Initial use:

- consultations;
- policy statements;
- discussion papers;
- finalised guidance;
- Handbook changes, once a Handbook collector exists;
- regulatory signals and implementation material, by link and listing title unless the Handbook licence applies.

### GOV.UK / HM Treasury / HMRC

- GOV.UK: `https://www.gov.uk/`
- GOV.UK Content API: `https://content-api.publishing.service.gov.uk/`
- GOV.UK Search API: `https://www.search-api.publishing.service.gov.uk/`
- HM Treasury: `https://www.gov.uk/government/organisations/hm-treasury`
- HMRC: `https://www.gov.uk/government/organisations/hm-revenue-customs`

Licence:

- GOV.UK content is available under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) unless the page says otherwise. Crown copyright and third-party material on a page stay under that exception.

Initial use:

- consultations and calls for evidence;
- consultation responses;
- policy papers;
- speeches and announcements;
- Budget/fiscal-event documents;
- tax-policy development and guidance.

### UK Parliament

- Developer hub: `https://developer.parliament.uk/`
- Bills API: `https://bills-api.parliament.uk/`
- Hansard: `https://hansard.parliament.uk/`
- Licence text: `https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/`

Licence:

- The UK Parliament APIs are covered by the [Open Parliament Licence v3.0](https://www.parliament.uk/site-information/copyright-parliament/open-parliament-licence/).

Initial use:

- Bill stages;
- amendments;
- statutory-instrument parliamentary progress;
- written statements/questions;
- committee activity;
- political and scrutiny signals.

### UK legislation

- legislation.gov.uk: `https://www.legislation.gov.uk/`
- Developer information: `https://www.legislation.gov.uk/developer`

Licence:

- legislation.gov.uk content is available under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

Initial use:

- Acts;
- statutory instruments;
- draft instruments where available;
- commencement and amendment history as events in a flow;
- canonical legal text and metadata.

### Prudential Regulation Authority / Bank of England

- PRA policy: `https://www.bankofengland.co.uk/prudential-regulation/policy`
- Bank of England: `https://www.bankofengland.co.uk/`
- PRA Rulebook: `https://www.prarulebook.co.uk/`
- Terms: `https://www.bankofengland.co.uk/legal`

Licence:

- Bank of England and PRA website content is for non-commercial use only: personal use, or internal use within an organisation. Reuse beyond that needs permission from the Bank.
- PRA Rulebook reuse needs permission. Requests go to PRA Firm Enquiries, as set out on the Bank's legal page. PolicyFlow must not copy Rulebook text into this repository.
- The Bank of England Database of statistics is a narrower exception: the Bank publishes that database under the Open Government Licence v3.0, with some third-party series excluded. That exception does not license PRA policy text or the Rulebook.

Initial use:

- consultation papers;
- policy statements;
- supervisory statements;
- prudential rule changes;
- official cost-benefit material;
- financial-system statistics, under the database licence above.

## Sources resolved elsewhere

Company identity, filings metadata and economic series can be cited later as `entity_ref` schemes. The entity and relationship records themselves belong to PolicyGraph and to `mindblastsg/policy-data-core`. Record the licence before any collector for these sources is added.

### Companies House

- Developer API: `https://developer.company-information.service.gov.uk/`

### Office for National Statistics

- Developer portal: `https://developer.ons.gov.uk/`

### Office for Budget Responsibility

- Data: `https://obr.uk/data/`

## Source classes

Each source adapter should declare one of the following broad classes:

- `authoritative_state`
- `formal_process`
- `political_signal`
- `impact_evidence`

A source class describes how the source should be interpreted. It does not remove the need for record-level provenance or the licence above.
