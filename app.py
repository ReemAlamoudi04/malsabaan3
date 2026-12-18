"""Streamlit POC with server-side request storage and protected administration."""
from pathlib import Path
import re
import secrets
import time
import logging
import traceback
import streamlit as st
import streamlit.components.v1 as components
from storage import Store
from client_encryption import recipient
from admin import show_admin
from privacy_config import PrivacyConfig
from security_monitor import deliver_alerts

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Admin panel" if st.query_params.get("admin") == "1" else "Mohammed Al Sabaan | محمد السبعان", page_icon=str(ROOT / "website/assets/logo-mark.png"), layout="wide", initial_sidebar_state="collapsed")

def secret(key, default=''):
    try:
        return str(st.secrets.get(key, default))
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        return default

@st.cache_resource
def storage(schema_version):
    return Store(path=str(ROOT / 'data/preview.sqlite3'), encryption_key=secret('DATA_ENCRYPTION_KEY'))

try:
    # Invalidate pre-upgrade Streamlit handles so Store migrates the privacy request log.
    store = storage(schema_version="website-dsr-v3")
    policy = PrivacyConfig.load(secret)
    if store.maintenance_due():
        store.purge_expired(policy)
    phone = '966583077488'
    if st.query_params.get('admin') == '1':
        show_admin(store, secret('ADMIN_PASSWORD'), phone, secret)
        st.stop()
    contact = store.settings(phone)
    analytics_enabled = store.analytics_enabled(policy)
except Exception as exc:
    # Log the exception type and code locations, without exception messages or
    # local variables that could contain consultation details or credentials.
    logging.getLogger(__name__).error(
        'Dashboard/service failure [%s]\n%s',
        type(exc).__name__, ''.join(traceback.format_tb(exc.__traceback__)),
    )
    # Do not expose database paths, records or credentials in the public app.
    st.error('The service is temporarily unavailable. Please try again shortly.')
    st.stop()

if not re.fullmatch(r'\d{8,15}', contact['whatsapp']):
    st.error('Set WHATSAPP_NUMBER in Streamlit Secrets before sharing this preview.')
    st.stop()

st.markdown('''<style>
[data-testid="stHeader"], [data-testid="stToolbar"], #MainMenu, footer {display:none!important}
[data-testid="stMainBlockContainer"]{padding:0!important;max-width:100%!important}
[data-testid="stMain"]{overflow-y:auto!important;overflow-x:hidden!important}
[data-testid="stVerticalBlock"]{gap:0!important}
iframe[title$=".alsabaan_website"],iframe[title="alsabaan_website"]{width:100%!important;height:100dvh!important;border:0!important;display:block}
[data-testid="stCustomComponentV1"]{height:100dvh!important}
body{background:#183756}
</style>''', unsafe_allow_html=True)

if 'event_nonce' not in st.session_state:
    st.session_state.event_nonce = secrets.token_urlsafe(24)
public_key = secret('CONSULTATION_PUBLIC_KEY').strip()
try:
    recipient_id = recipient(public_key)
except (ValueError, TypeError):
    public_key, recipient_id = '', None
website = components.declare_component('alsabaan_website', path=str(ROOT / 'website'))
event = website(recipientKey=public_key, contact=contact, privacy=dict(policy.public(),analyticsApproved=analytics_enabled), nonce=st.session_state.event_nonce, receipt=st.session_state.get('receipt'), key='firm-website', default=None)
if isinstance(event, dict) and event.get('id') != st.session_state.get('last_event'):
    ident = event.get('id')
    if not isinstance(ident, str) or len(ident) > 40 or event.get('nonce') != st.session_state.event_nonce:
        st.stop()
    receipt = {'id': ident, 'ok': False}
    try:
        if event.get('kind') in ('visit','consent') and not analytics_enabled:
            raise ValueError('Visit recording is disabled.')
        if event.get('kind') in ('request', 'privacy_request') and not policy.approved:
            raise ValueError('Privacy configuration must be approved before collection.')
        if event.get('kind') == 'delete_data':
            if event.get('confirmed') is not True:
                raise ValueError('Deletion confirmation required')
            store.delete_owned_data(event.get('owner_token'))
        elif event.get('kind') == 'consent':
            store.record_consent(event.get('owner_token'),'analytics',event.get('decision'),event.get('policy_version'),ident=event['id'])
        elif event.get('kind') == 'visit':
            store.visit(event, secret('ANALYTICS_SALT', 'alsabaan-demo-anonymous-counts'))
        elif event.get('kind') in ('request', 'privacy_request'):
            if event.get('attachments'):
                raise ValueError('New document uploads are not accepted.')
            recent = [t for t in st.session_state.get('request_times', []) if time.time()-t < 600]
            if len(recent) >= 20:
                raise ValueError('Too many requests; please try again later.')
            if event['kind'] == 'privacy_request':
                store.submit_dsr(event)
            else:
                store.request(event, recipient_id)
            st.session_state.request_times = recent + [time.time()]
        else:
            raise ValueError('Unsupported event')
        receipt['ok'] = True
    except Exception:
        store.security_event('invalid_event')
        receipt['error'] = 'We could not save the request. Check your details or try again shortly.'
    deliver_alerts(store, secret)
    st.session_state.last_event = ident
    st.session_state.receipt = receipt
    st.rerun()
