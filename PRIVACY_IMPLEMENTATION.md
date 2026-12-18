## Visit controls and dates

Under **Visits → Manage visit recording**, the office can separately review hosting and retention, enable consent-based analytics or pause it. The consultation gate remains independent. Without a stored choice, the deployment privacy setting supplies the initial default. An explicit pause takes precedence. Reconfirm if the policy version, hosting or retention changes. The analytics_control row holds that decision and its scope in the same SQLite database. Changes apply on reload. With consultation intake disabled, an approved analytics schedule expires only visits and their consent records, including after pausing. Run scheduled maintenance for independent expiry.

Only public tabs with analytics consent are eligible. Reloading normally reuses the tab identifier. Distinct browsers count unique stored identifiers across the selected inclusive Riyadh dates. The today counter always uses today. This is not a count of people. A storage reset can erase past counts and the local approval. Run `python tests/browser_visits.py` with Chrome and Playwright for an isolated check of the controls, consent and public contact links.

> Interface revision: at the owner’s request, the public **My data** section and links have been removed, and the consultation form no longer accepts document uploads. The server rejects new attachment payloads. Privacy rights are exercised by contacting the office; verified admin deletion remains. Historical attachments remain available to authorized admins and are still covered by deletion/retention. The original implementation notes below describe the underlying key-based erasure service, which now has no public self-service interface.

# Privacy implementation, release decisions and tests

## What changed

1. Audited actual flows before edits. No customer accounts/signup or AI were found, so no fictitious registration, account deletion or AI-consent interface was added. Privacy links now sit at the consultation acknowledgement, footer and data settings. Existing page is expanded in Arabic/English.
2. Added server-time, policy-versioned consultation and analytics consent records. Old consents are not backfilled as though newly granted. Client analytics preferences from an old policy version prompt again. Fresh consultation collection is disabled unless `PRIVACY_CONFIGURATION_APPROVED="true"`.
3. Added My data (footer → My data, or Privacy page): private-key proof, confirmation, hard deletion of all matching enquiries/notes/attachments/consents/visits; browser `alsabaan-*` storage/form/upload buffer cleanup. Admin individual deletion needs current password plus an identity-verification confirmation. Older requests can be searched; no public delete-by-email/phone endpoint exists.
4. Added PII-free security logging, auth/access/download thresholds, persistent alert queue and optional SMTP delivery, an admin Security monitoring panel and `BREACH_PLAN.md`. Bulk table CSV export is disabled. Existing individual downloads are logged when clicked; browser copies are not revocable.
5. Added configurable retention and `maintenance.py`. Fresh automatic maintenance runs at most daily on app activity; a host scheduler must run hourly for independent expiry and alert delivery. No live purge or external alert was run during development.
6. `ai_privacy.py` refuses every AI transfer. Masking helper is tested but intentionally not described as anonymization. No provider adapter exists; no AI credentials, SDK or outbound call was added.

## Required operator/legal decisions before enabling collection

- Approve actual purposes, lawful basis/consent, rights process, notice and office privacy contact. App wording does not replace a legal review.
- Approve enquiry/attachment **30-day**, analytics **30-day**, security **90-day** proposed schedules. Those are operational defaults, not PDPL statutory periods. They apply from creation, including open enquiries. **This is not a client matter records system.** Move ongoing matters into an approved system with its own schedule; determine statutory obligations and legal holds there. Stop scheduled expiry if a valid hold applies; resolve before resuming. There is no per-record legal-hold workflow in this prototype.
- For migrated legacy analytics with no ownership key, individual attribution cannot be reconstructed. The approved expiry job removes them on schedule. For legacy enquiries, verify identity and search/delete through admin.
- Set `ANALYTICS_SALT` to a unique random secret (32+ characters); rotate with a plan for old unowned hashes.
- Set `SECURITY_ALERT_TO`, `SMTP_HOST/PORT/FROM/USERNAME/PASSWORD` to a monitored mailbox/approved processor. Test delivery. Assign named incident commander, responder and backup in the breach plan. App deployment does not provision mailbox, on-call service or scheduler.
- Verify provider contracts/subprocessors, hosting logs, platform analytics, backups, exported files, WhatsApp retention and cross-border transfer conditions. No code can certify deletion of those copies. Add actual SMTP provider/country/retention to the notice when selected.
- Keep `PRIVACY_CONFIGURATION_APPROVED="false"` until those decisions are made. The current live website is unchanged by these local edits; deploying this unapproved configuration intentionally disables new public submissions and defaults analytics to off, not existing admin access or deletion.

## Where hosting is today

The supplied live URL is `malsabaan3.streamlit.app`. `app.py` uses SQLite at `data/preview.sqlite3`, not a remote DB; attachment contents are SQLite BLOBs on the same server. Streamlit Community Cloud is provided by Snowflake and [hosts all apps in the US, not configurable](https://docs.streamlit.io/deploy/streamlit-community-cloud/status). This does not identify the exact underlying data centre, backup region or full subprocessor chain; obtain those contract facts from the host. The code cannot independently attest to physical disk location. Changing the text of `DATA_HOSTING_COUNTRY` does not move any data.

Community Cloud also overrides local usage-statistics configuration. The app-level consent does not disable platform collection. A Saudi deployment needs its own verified infrastructure, not a DNS change alone.

## Moving into Saudi Arabia

A concrete candidate is a VM in Google Cloud **Dammam `me-central2`**, subject to account access, procurement and legal/security assessment. Official [Compute Engine region list](https://docs.cloud.google.com/compute/docs/regions-zones) confirms that location. This is a migration option, not a hosting purchase or a claim that it has been provisioned.

1. Provision Saudi-region compute, encrypted persistent storage, TLS ingress, restricted networking, monitoring and Saudi-region backup/log destinations. Review support-access and other cross-border subprocessors too.
2. Run Streamlit on the VM with a persistent mounted `data/` volume and TLS reverse proxy. One instance can keep SQLite; for multiple instances, migrate the SQL schema and transactional deletion to a managed database in an approved region. Verify each chosen service actually exists there.
3. Keep attachments within the same protected storage, or implement lifecycle/erasure for an approved Saudi bucket. Do not introduce a bucket without adding it to the deletion inventory.
4. Configure secrets, retention and SMTP; self-host licensed fonts to remove Google Fonts requests; review WhatsApp/maps/social links and platform telemetry. Set hosting disclosure to facts only after provisioning.
5. Schedule `maintenance.py` hourly with the same config/environment and DB path; configure exit-failure alerts, backups and evidence procedures. Example crontab: `0 * * * * cd /srv/alsabaan && /srv/venv/bin/python maintenance.py` (use a service account with a protected environment, not credentials in crontab).
6. Quiesce writes, transfer only necessary records over encrypted transport, reconcile deletion requests/expiry, verify counts and deletion, switch DNS for `alsabaanlaw.com.sa`, then remove old data/deployment and address provider backup/log retention in writing. Test restoring backups without reviving erased records.

## AI requirements if a feature is added later

Current state: no provider, no transfer, all calls to the guard are blocked. There are no active provider “no training” or “zero retention” settings to claim. Before implementing an adapter: display provider, purpose, destination and data categories; obtain optional purpose-specific consent; store server timestamp/version/provider in a reviewed schema; allow refusal and withdrawal; minimize structured fields; redact identifiers including names and Arabic numerals; review free text and attachments for indirect identification; contractually verify retention/training, support logs, backups and region; implement provider deletion hooks; add exact provider settings to code/config and integration tests. Disabling storage flags alone is insufficient to prove zero retention. No AI consent is silently inferred from consultation consent.

## Verification performed / manual testing

Run `python3 -m unittest discover -s tests -v` and `node tests/test_privacy_frontend.cjs`. These use temporary databases and mocked SMTP, never production data or actual mail.

- Privacy/consent: open with cleared browser preferences, inspect Arabic/English Privacy link from form/footer/My data. New policy prompts again. Unapproved configuration must reject new collection, including direct forged events.
- In an isolated approved test deployment only: submit one fake consultation with a PDF; verify `consents` server timestamp/version and no personal fields in the WhatsApp URL. Refuse WhatsApp notice; no request should be sent. Opt into analytics and then withdraw; no new visits afterwards.
- Backend deletion (automated test only): use the private test key; invoke the erasure service; DB request/attachment/consent/visit rows must be absent and local keys/fields/files cleared. Retry succeeds harmlessly. Another browser's data must remain. Wrong/missing key cannot delete by phone/email. Use admin password-confirmed delete for a legacy request.
- Retention: `python maintenance.py --check` is read-only. In a **test DB only**, approve config and seed old records; run maintenance and verify expiry including BLOBs and consent. Do not trial expiry on real client records.
- Security: five failed logins queue an auth-spike alert; successful admin login and password change queue alerts. Simulate ten attachment downloads or 100 different request views in 15 minutes. Confirm panel visibility, failed SMTP queue retention and actual mail delivery only after owner-configured mail is tested. Test scheduler failure alerts externally.
- AI: `send_to_ai` always raises; masking tests cover email, Saudi mobile and ID examples. No external provider receives data during tests.
- Visual verification: functional/frontend tests do not replace a browser inspection at desktop/mobile widths. Confirm notice, deletion confirmation and Arabic focus/reading direction in the live preview before publishing.

Full table-by-table coverage and unavoidable external erasure boundaries: `DATA_INVENTORY.md`. Production rollout is intentionally pending the decisions above; this work is not a certification of PDPL compliance.
