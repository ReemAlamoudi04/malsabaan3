# Mohammed Al Sabaan — malsabaan3

Video hero with centered statement, vision and mission boxes, about section, six opening expertise boxes and a separate consultation page.

This is a standalone saved review app. Upload this folder’s CONTENTS to a separate GitHub repository and deploy `app.py` on Streamlit Community Cloud. Use Python 3.11 and add your own `WHATSAPP_NUMBER` in app Secrets. Optional `ADMIN_PASSWORD` (12+ characters) enables `?admin=1`. No real secrets, client records or analytics database are included.

Run locally from this folder: `python -m streamlit run app.py`. Copy secrets.example.toml to .streamlit/secrets.toml locally and replace the placeholders. Do not commit that file.

Each deployment uses its own local data/preview.sqlite3; cloud restarts can erase demo storage. Use test data for review. See DEPLOY_EACH_VERSION.md for full instructions and current private-app limits.


## Privacy implementation (22 November 2026)

See [PRIVACY_IMPLEMENTATION.md](PRIVACY_IMPLEMENTATION.md) for release decisions, configuration, hosting migration and testing; [DATA_INVENTORY.md](DATA_INVENTORY.md) for every table/storage/recipient; [BREACH_PLAN.md](BREACH_PLAN.md) for incident response (Arabic, with responsible-people table and alert-email setup); and [DSR_PROCEDURE.md](DSR_PROCEDURE.md) for privacy requests, logged in Admin → Data subject requests. New collection defaults to disabled until the office approves retention/hosting and sets `PRIVACY_CONFIGURATION_APPROVED="true"`. Admin access and verified deletion remain available. Do not enable collection before configuring alerts and independent maintenance.
