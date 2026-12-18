"""Run hourly/daily using the host scheduler. Never pass credentials as arguments.
Example: python maintenance.py --check (non-destructive configuration check)
Approved deletion: python maintenance.py
Reads environment; the Streamlit app separately reads its Secrets UI.
"""
import argparse
import os
from pathlib import Path
from privacy_config import PrivacyConfig
from storage import Store
from security_monitor import deliver_alerts


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    policy=PrivacyConfig.load(os.environ.get)
    if args.check:
        print('Retention enabled:',policy.approved)
        print('Hosting:',policy.provider,policy.country)
        print('Days (requests / analytics / security):',policy.requests_days,policy.analytics_days,policy.security_days)
        print('SMTP alert settings present:',all(os.environ.get(k) for k in ('SECURITY_ALERT_TO','SMTP_HOST','SMTP_FROM','SMTP_PASSWORD')))
        return
    if not policy.approved:
        raise SystemExit('Retention not run: approve configuration first.')
    store=Store(os.environ.get('DATABASE_PATH',str(Path(__file__).parent/'data/preview.sqlite3')), encryption_key=os.environ.get('DATA_ENCRYPTION_KEY'))
    store.purge_expired(policy)
    if not deliver_alerts(store,os.environ.get):
        raise SystemExit('Retention completed, but email alerts are not configured or delivery failed.')
    print('Maintenance completed.')

if __name__=='__main__':
    main()
