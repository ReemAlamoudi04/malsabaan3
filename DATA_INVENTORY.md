> Current interface: public “My data” controls and document uploads were removed at the owner’s request. New uploads are rejected server-side. The internal browser-key erasure service is retained, but users request deletion through the office and authenticated admins perform verified deletion. Legacy attachment records are still included in erasure and retention.

# Data inventory and deletion coverage

Audit scope: `malsabaan3` at 22 November 2026. No customer account or signup system exists. A single shared office admin password exists; do not describe it as individual staff accounts. No AI, auth SaaS, cloud bucket, payment processor, advertising SDK, or external analytics SDK appears in application source. Platform-managed collection may differ.

## Application stores

See [database encryption and upgrade](README.md#database-encryption-and-upgrade) for protected fields and key handling. The `encryption_v1` table stores an authenticated key check for the life of the database. It contains no client data or encryption key.

All tables live in `data/preview.sqlite3` on the app server. New requests use an unguessable 256-bit deletion capability stored in the browser; the server stores its SHA-256 hash, never the key. Possessing the key authorizes deletion; keep it private. Legacy requests have no key and require admin identity verification.

| Table/location | Fields/data | Purpose | Deletion/retention |
|---|---|---|---|
| `encrypted_forms` | Request UUID, browser-encrypted form and notes, key fingerprint, revision | Local reading after admin login. Only the public key belongs in server configuration. | Foreign key cascade on consultation deletion and expiry. The lawyer holds the passphrase-protected private key file outside the service. |
| `consultations` | UUID, timestamps, status, source, language, service, name, mobile, email, subject, details, notes, owner hash. For new forms the contact and content columns hold encrypted empty values. | Respond/follow up | Browser-key delete removes every linked request; verified admin delete handles legacy/individual requests. Proposed 30 days from creation, including open requests; legal review needed before approval. |
| `attachments` | UUID, request UUID, timestamp, sanitized filename, file BLOB | Enquiry evidence | Explicit child deletion before parent, including legacy schemas. Same 30-day schedule. No separate upload directory or bucket. |
| `visit_history` | Riyadh date and count only | Historical traffic reports | Indefinite daily totals on expiry, no identifiers |
| `visits` | UUID, salted visitor hash, timestamp, analytics-key hash | Optional visitor counts | Uses a separate browser analytics key (`alsabaan-analytics-key`), never the consultation key; the server rejects reuse in either direction and unlinks legacy rows on startup. 30-day expiry. |
| `dsr_requests` | UUID, received/due/closed timestamps, request type, channel, encrypted requester reference (website name, mobile, optional message and policy version, or legacy reference), identity-verified flag, extension reason, status, notes | Log of privacy requests (PDPL Art. 4, 21; Reg. Art. 3) | Closed requests expire after `DSR_RETENTION_DAYS` (proposed 730). Procedure: `DSR_PROCEDURE.md`. |
| `consents` | UUID, owner hash, optional request UUID, purpose, decision, policy version, server UTC timestamp | Consultation acknowledgement / analytics choices | Erased by key, request delete, or corresponding purpose's expiry. No AI consent because AI is disabled. No retroactive evidence fabricated for old rows. |
| `security_events` | UUID, allowlisted event category, UTC timestamp, count | Detect/administer incidents | 90-day expiry. No client identifiers, keys, content, filenames or target IDs are stored; events cannot be linked to individual clients. |
| `security_alerts` | UUID, category, timestamps/delivery state | Operator alerts | 90-day expiry. No client data; copies delivered by SMTP follow recipient/provider retention. |
| `login_attempts` | random UUID + timestamp only | Shared admin throttling | 15-minute cleanup at next login check; maintenance caps at one day. No typed passwords or usernames. |
| `admin_credentials` | password salt, PBKDF2 digest, random credential version | Office admin authentication | Password rotation overwrites. Not linked to customers. Removing office administration requires operator removal of DB credential and bootstrap secret together. |
| `office_settings` | public office phone/address/hours/map coordinates/link, privacy email, licence/CR number | Office configuration | Not client data; edited by admin. No fixed expiry for active office settings. |
| Streamlit Secrets / environment | bootstrap password, analytics salt, optional SMTP credentials and mailbox, configuration | App operation | Operator-managed; never committed. Rotate/remove through provider. |
| browser `alsabaan-data-key` | private deletion key | Proof of control | Cleared locally after successful deletion; recovery requires saved key or verified admin assistance. |
| browser `alsabaan-visitor`, `alsabaan-visit`, `alsabaan-analytics-key` | random IDs | Optional analytics, separate from the consultation key | Cleared on successful delete, or consent refusal; existing server visits expire or are key-deleted. |
| browser `alsabaan-consent`, `alsabaan-consent-policy`, `alsabaan-language` | choices/version/language | Preferences | All `alsabaan-*` local/session storage cleared after deletion. Other browsers need separate deletion; browser/platform cookies are not controlled here. |
| frontend form/File objects | unsent fields/files, temporary Base64 | Submission | Reset after success/deletion; JavaScript/browser GC and OS memory are not guaranteed physical erasure. |
| Streamlit session/component values and admin browser DOM | submitted event, rendered records/attachments | Transport / UI | No `cache_data` for client records; `cache_resource` caches only Store handle. Reruns replace views; copies in another active session/browser cannot be remotely erased. Operator must close/restart sessions and remove exports. |
| SQLite journal/free pages | transient DB data | Transactions | `secure_delete=ON`, DELETE journaling, explicit transactions and VACUUM after deletion/expiry. This is application-level erasure, not proof of erasure of cloud snapshots, disk blocks or filesystem backups. |
| application error output | exception type and code locations only | Diagnostics | Does not deliberately include submitted values, tokens or raw exception messages. Historical/provider logs require provider review; no API available here to purge them. |

## Outside recipients

- **Streamlit Community Cloud / Snowflake**: app hosting, all submitted records/attachments and network/session metadata. Official docs say US hosting; this cannot be changed to Saudi Arabia within Community Cloud. Infrastructure/subprocessor placement and backup/log retention require provider confirmation. Community Cloud overrides `gatherUsageStats=true` even though local config requests false: disclose platform analytics; the app's own consent cannot control that platform collection.
- **Google Fonts** (`fonts.googleapis.com`, `fonts.gstatic.com`): font HTTP requests disclose IP/user-agent/network metadata on website/admin load. Self-host licensed fonts to remove this transfer before strict residency rollout.
- **Google Maps** (`maps.app.goo.gl`/Google): external link, no embedded map found. Provider gets connection data if clicked.
- **WhatsApp / Meta**: generic message URL after notice/confirmation. Previously the site put name/mobile/email/subject/description in the URL; new code removes those. Subsequent chats are outside application deletion. Office must delete its copies and pursue provider requests as appropriate; cannot erase recipient/user devices via this app.
- **X** and **TikTok**: external social profile links only; no embedded SDK. Each receives connection metadata when opened.
- **GitHub**: source/deployment integration only. Runtime database/files/secrets are gitignored. Audit history separately for any prior accidental commits; this review does not certify all remote history.
- **Optional SMTP processor and alert mailbox**: only activated with explicit operator configuration. Receives categories/timestamps, sender/recipient email. Update recipient inventory, retention and contracts once chosen. Not configured or contacted during this implementation.
- **OpenAI / ChatGPT / Anthropic / Claude / other AI**: none connected. `ai_privacy.send_to_ai` always refuses. No provider retention/training settings are claimed active.

## What cannot be honestly confirmed erased

Application rows and attached BLOBs are handled and tested. Remote hosting logs/backups, SMTP copies, other browser snapshots, old WhatsApp URLs/history/chats and downloaded admin copies are not deletable with these database commands. Maintain a processor/backup inventory, verify identity for legacy data, remove office exports/chat copies, request processor erasure and document completion. Do not tell a user that *all* copies everywhere were erased until those steps are confirmed. No soft-delete flag is used.

Security logs deliberately omit customer references; retain anonymous event counts for detecting incidents. This does not justify retaining PII in provider logs. Configure minimization, expiry and contracts there.
