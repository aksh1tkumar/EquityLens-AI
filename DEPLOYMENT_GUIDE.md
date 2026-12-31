# Deployment guide

## Public demonstration

Use the offline interface only. A clean checkout with no local secrets starts locked. The lock disables provider requests, imports, company research, report generation and external AI. Visitors can search the bundled Indian listing directory and read the methodology. A query parameter or a reversible demo toggle is insufficient for public access.

After release approval, use [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud) on the free plan only. Stop if billing or a paid resource is required.

1. Publish only the reviewed source branch with a clean history. Exclude historical branches, the local Git directory, private filings, samples, uploads, keys, personal paths and reference artwork.
2. Select `app.py` at the repository root and Python 3.12 in [Advanced settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy). The runtime dependencies are pinned in `requirements.txt`. Let the platform supply its server binding. Local settings use loopback.
3. Leave [Cloud secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) empty. Never set `EQUITYLENS_DEMO_ONLY=0` on the host. If the host supports environment configuration, set `EQUITYLENS_DEMO_ONLY=1` to enforce the lock.
4. Verify the offline notice, company selection and navigation in a fresh session. Confirm that the demo toggle, provider access, uploads, AI sharing and downloads are unavailable. Stop the app if any check fails.

The directory uses [kjhq CC0 reference data](https://huggingface.co/datasets/kjhq/India-Stock-Symbols-and-Metadata), [Wikidata](https://www.wikidata.org/wiki/Wikidata:Licensing) and selected issuer identifiers. Its first line records the source dates. Listings may have changed and BSE codes are partial. Run `python -m equitylens.data.refresh_directory` locally and review the CSV changes before publishing a refresh. The deployed search needs no network access.

## Private local research

Keep the server bound to 127.0.0.1. The existing private installation uses a local `.streamlit/secrets.toml` and loopback configuration. For a local session without that file, set the process variable `EQUITYLENS_DEMO_ONLY` to `0` before launch only if the intended data access is permitted. Set it to `1` to force offline presentation. Restart Streamlit after changes.

Use the [assistant setup](FINANCIAL_METHODOLOGY.md#research-assistant) for optional Groq Free access. Never commit real credentials, send raw news or uploads to AI, or enable a paid fallback. Keep downloaded reports private. The website generates both reports in memory. The optional `tests.live_batch` and `tests.live_reports` modules contact providers and the latter writes ignored test exports.

## Data rights

[Yahoo Finance](https://help.yahoo.com/kb/account/SLN2310.html) prohibits redistribution of its information. The [NSE data policy](https://nsearchives.nseindia.com/s3fs-public/inline-files/NSE_Data_Sharing_and_Usage_Policy_0.pdf) restricts redistribution to agreed uses. An open-source library licence does not grant publication rights for the data it retrieves.

Keep Yahoo prices, financials, company profiles, indices, peer data, news, exchange disclosures, private issuer archives and derived exports out of the hosted demo. Obtain separate clearance for the intended use of exchange, issuer, publisher, index and AI content before considering connected hosting. Reassess privacy, access controls, session isolation and quotas before any such change.
