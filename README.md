# Mohammed Al Sabaan — malsabaan3

Video hero with centered statement, vision and mission boxes, about section, six opening expertise boxes and a separate consultation page.

This is the approved deployment source for the office website. Use branch `approved/malsabaan3` in the malsabaan3 repository. The application entry point is `app.py`. See [deployment instructions](DEPLOY_EACH_VERSION.md) before starting the app. Source approval does not enable personal data collection.

## Browser encryption for new consultations

1. On the lawyer’s trusted device, open `generate-office-key.html` from a trusted copy of this project with `website/secure/box.js` alongside it in that directory structure. It works offline. Use a unique, long passphrase. Save the encrypted private JSON outside the project and protect an offline recovery copy. Keep the passphrase separately. Never put either on the server or in source control.
2. Copy only the generated `CONSULTATION_PUBLIC_KEY` line to Streamlit Secrets. Keep `DATA_ENCRYPTION_KEY` for the separate database encryption layer. Deploy `client_encryption.py` and all of `website/secure/` along with the app, use HTTPS and restart. Existing collection approval settings still apply. Without a valid recipient the form cannot submit. Use synthetic data to test the full flow before accepting clients.
3. After admin sign-in, choose the local key file inside Encrypted consultations and enter its passphrase. Search runs on the current 50-record page. Save edits before changing selection. Lock the reader when done. It clears its display and key reference after ten minutes of inactivity. If replacing the public key, retain old files and passphrases for old records. No server reset recovers a lost key.
4. New form contents and admin notes use fresh AES-256-GCM keys wrapped with RSA-3072 OAEP/SHA-256. The record ID, purpose and recipient fingerprint are bound to both operations. The private key file uses PBKDF2-SHA256 (600,000 iterations) and AES-256-GCM. The server validates envelope structure and size. It cannot verify the content of encrypted fields or authenticate the sender from a public key. Treat submissions as untrusted.
5. Legacy records, previous attachments, privacy rights logs and WhatsApp messages are outside this browser encryption layer. Metadata including language, status, request ID, timestamps and consent remains visible. The browser must trust the delivered JavaScript and public key. A compromised server could replace either for future sessions. Protect deployment access and endpoints. This change alone does not establish transfer compliance.

Run `node tests/box.cjs` and `python -m unittest discover -s tests`. The optional `python tests/browser_encryption.py` needs Playwright and Chrome. It uses disposable credentials and an isolated local copy of the app.

## Database encryption and upgrade

1. Before upgrading, stop all writers including maintenance. Make a protected, encrypted recovery backup of the existing database. Keep older app versions away from the upgraded database.
2. For a new deployment generate one key with `openssl rand -base64 32`. Set `DATA_ENCRYPTION_KEY` in Streamlit Secrets and the same value in the maintenance job environment. Keep a separate recovery copy in a secret manager. Never upload local secrets or reuse the development key in production. For an encrypted database restore its original key. Changing the setting cannot rotate the key and losing it prevents recovery.
3. Install requirements and deploy all Python modules including `field_encryption.py`. The first Store startup (app or maintenance) encrypts existing records in one transaction. Allow disk space for the rollback journal. Check authenticated search and downloads before restarting scheduled jobs. A failed migration rolls back. A missing or mismatched key blocks startup. Restoring an old backup requires protecting any plaintext it contains.

AES-256-GCM protects the consultation service, name, mobile, email, subject, details and notes, legacy attachment names and bytes, and privacy request references, notes and extension reasons. IDs, timestamps, status, routing and other operational fields remain available to SQLite. Admin search scans matching status rows in server memory. The app server has the key. Secure the host, connections and backups separately.

## Privacy implementation (22 November 2026)

See [PRIVACY_IMPLEMENTATION.md](PRIVACY_IMPLEMENTATION.md) for release decisions, configuration, hosting migration and testing; [DATA_INVENTORY.md](DATA_INVENTORY.md) for every table/storage/recipient; [BREACH_PLAN.md](BREACH_PLAN.md) for incident response (Arabic, with responsible-people table and alert-email setup); and [DSR_PROCEDURE.md](DSR_PROCEDURE.md) for privacy requests, logged in Admin → Privacy → Log a privacy request. New collection defaults to disabled until the office approves retention/hosting and sets `PRIVACY_CONFIGURATION_APPROVED="true"`. Admin access and verified deletion remain available. Do not enable collection before configuring alerts and independent maintenance.
