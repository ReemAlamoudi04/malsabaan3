"""Validated storage for requests, anonymous browser visits and office settings."""
from client_encryption import validate_box
from field_encryption import FieldEncryption, FIELDS
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
import base64
import binascii
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import uuid
from urllib.parse import urlparse

DEFAULTS = {"whatsapp": "", "address_ar": "جدة، المملكة العربية السعودية", "address_en": "Jeddah, Saudi Arabia", "latitude": 25.0048611, "longitude": 46.6021667, "maps_url": "https://maps.app.goo.gl/cBHxwKfLqGYcoLCr8", "hours_ar": "الأحد – الخميس، ٩ صباحًا – ٥ مساءً", "hours_en": "Sunday–Thursday, 9am–5pm", "privacy_email": "", "license_number": ""}

MAX_ATTACHMENTS = 3
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
ZIP_SIGNATURE = b'PK\x03\x04'
ATTACHMENT_SIGNATURES = {
    'pdf': (b'%PDF-',),
    'png': (b'\x89PNG\r\n\x1a\n',),
    'jpg': (b'\xff\xd8\xff',),
    'jpeg': (b'\xff\xd8\xff',),
    'doc': (b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1',),
    'docx': (ZIP_SIGNATURE,),
}

def now():
    return datetime.now(timezone.utc).isoformat()

def valid_id(value):
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid request identifier")

def text(value, limit, required=False):
    if not isinstance(value, str):
        raise ValueError("Invalid text field")
    value = value.strip()
    if len(value) > limit or (required and not value):
        raise ValueError("Missing or oversized field")
    return value

def attachment(item):
    if not isinstance(item, dict):
        raise ValueError('Invalid attachment')
    name = re.sub(r'[\x00-\x1f\x7f/\\\\]', '_', text(item.get('name', ''), 200, True))
    extension = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
    if extension not in ATTACHMENT_SIGNATURES:
        raise ValueError('Unsupported attachment type')
    encoded = item.get('data')
    if not isinstance(encoded, str) or len(encoded) > (MAX_ATTACHMENT_BYTES + 2) // 3 * 4:
        raise ValueError('Attachment too large')
    try:
        content = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError('Invalid attachment')
    if not content or len(content) > MAX_ATTACHMENT_BYTES:
        raise ValueError('Attachment too large')
    if not content.startswith(ATTACHMENT_SIGNATURES[extension]):
        raise ValueError('Attachment content does not match its type')
    return name, content

def validate_settings(data):
    result = {k: data.get(k, v) for k, v in DEFAULTS.items()}
    result['whatsapp'] = str(result['whatsapp']).translate(str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹','01234567890123456789'))
    result['whatsapp'] = re.sub(r'[+\s()-]', '', str(result['whatsapp']))
    if re.fullmatch(r'05[0-9]{8}', result['whatsapp']):
        result['whatsapp'] = '966' + result['whatsapp'][1:]
    if not re.fullmatch(r'[1-9][0-9]{7,14}', result['whatsapp']):
        raise ValueError('Enter a phone number including its country code.')
    for field in ['address_ar', 'address_en', 'hours_ar', 'hours_en']:
        result[field] = text(result[field], 300, True)
    for field, bound in [('latitude', 90), ('longitude', 180)]:
        result[field] = float(result[field])
        if not -bound <= result[field] <= bound:
            raise ValueError('Invalid map coordinates.')
    result['privacy_email'] = text(result['privacy_email'], 254)
    if result['privacy_email'] and not re.fullmatch(r'[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+', result['privacy_email']):
        raise ValueError('Enter a valid privacy email.')
    result['license_number'] = text(result['license_number'], 100)
    result['maps_url'] = text(result['maps_url'], 1000)
    parsed = urlparse(result['maps_url'])
    if parsed.scheme != 'https' or parsed.hostname not in ['maps.app.goo.gl', 'maps.google.com', 'www.google.com', 'google.com']:
        raise ValueError('Use an HTTPS Google Maps link.')
    return result

class Store:
    def __init__(self, path='data/preview.sqlite3', *, encryption_key):
        self.crypto = FieldEncryption(encryption_key)
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA secure_delete=ON')
        conn.execute('PRAGMA journal_mode=DELETE')
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def run(self, conn, sql, params=()):
        return conn.execute(sql, params)

    def initialize(self):
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            dsr_schema = "CREATE TABLE IF NOT EXISTS dsr_requests (id TEXT PRIMARY KEY, received_at TEXT NOT NULL, request_type TEXT NOT NULL CHECK(request_type IN ('access','copy','correction','deletion','withdrawal')), channel TEXT NOT NULL CHECK(channel IN ('email','phone','in_person','letter','whatsapp','website')), requester_ref TEXT NOT NULL, identity_verified INTEGER NOT NULL DEFAULT 0, due_at TEXT NOT NULL, extended INTEGER NOT NULL DEFAULT 0, extension_reason TEXT NOT NULL DEFAULT '', status TEXT NOT NULL CHECK(status IN ('open','completed','refused')), closed_at TEXT, notes TEXT NOT NULL DEFAULT '')"
            old_schema = c.execute("SELECT sql FROM sqlite_master WHERE name='dsr_requests'").fetchone()
            if old_schema and "'website'" not in old_schema[0]:
                # SQLite requires a table rebuild to widen the channel CHECK.
                c.execute("ALTER TABLE dsr_requests RENAME TO old_dsr_requests")
                c.execute(dsr_schema)
                c.execute("INSERT INTO dsr_requests SELECT * FROM old_dsr_requests")
                c.execute("DROP TABLE old_dsr_requests")
            for sql in [
                '''CREATE TABLE IF NOT EXISTS analytics_control (
                    id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL, version TEXT NOT NULL,
                    provider TEXT NOT NULL, country TEXT NOT NULL, days INTEGER NOT NULL, updated_at TEXT NOT NULL)''',
                'CREATE TABLE IF NOT EXISTS consultations (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN (\'open\',\'closed\')), source TEXT NOT NULL, language TEXT NOT NULL, service TEXT NOT NULL, name TEXT NOT NULL, mobile TEXT NOT NULL, email TEXT NOT NULL, details TEXT NOT NULL, notes TEXT NOT NULL DEFAULT \'\')',
                'CREATE TABLE IF NOT EXISTS visit_history (day TEXT PRIMARY KEY, total INTEGER NOT NULL)',
                'CREATE TABLE IF NOT EXISTS visits (id TEXT PRIMARY KEY, visitor_hash TEXT NOT NULL, created_at TEXT NOT NULL)',
                'CREATE TABLE IF NOT EXISTS consents (id TEXT PRIMARY KEY, owner_hash TEXT NOT NULL, request_id TEXT, purpose TEXT NOT NULL, decision INTEGER NOT NULL, policy_version TEXT NOT NULL, created_at TEXT NOT NULL)',
                'CREATE TABLE IF NOT EXISTS security_events (id TEXT PRIMARY KEY, category TEXT NOT NULL, created_at TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 1)',
                'CREATE TABLE IF NOT EXISTS security_alerts (id TEXT PRIMARY KEY, category TEXT NOT NULL, created_at TEXT NOT NULL, delivered_at TEXT)',
                'CREATE TABLE IF NOT EXISTS office_settings (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)',
                'CREATE TABLE IF NOT EXISTS admin_credentials (id INTEGER PRIMARY KEY CHECK(id=1), salt TEXT NOT NULL, digest TEXT NOT NULL, version TEXT NOT NULL)',
                'CREATE TABLE IF NOT EXISTS login_attempts (id TEXT PRIMARY KEY, created_at TEXT NOT NULL)',
                """CREATE TABLE IF NOT EXISTS encrypted_forms (
                    id TEXT PRIMARY KEY REFERENCES consultations(id) ON DELETE CASCADE,
                    payload TEXT NOT NULL, notes TEXT, revision INTEGER NOT NULL DEFAULT 0)""",
                'CREATE TABLE IF NOT EXISTS attachments (id TEXT PRIMARY KEY, consultation_id TEXT NOT NULL REFERENCES consultations(id), created_at TEXT NOT NULL, filename TEXT NOT NULL, content BLOB NOT NULL)',
                'CREATE INDEX IF NOT EXISTS attachments_consultation ON attachments(consultation_id)',
                'CREATE INDEX IF NOT EXISTS consultations_created ON consultations(created_at)',
                'CREATE INDEX IF NOT EXISTS visits_created ON visits(created_at)',
                dsr_schema,
            ]:
                self.run(c, sql)
            if 'subject' not in [row['name'] for row in self.run(c, 'PRAGMA table_info(consultations)')]:
                self.run(c, "ALTER TABLE consultations ADD COLUMN subject TEXT NOT NULL DEFAULT ''")

            for table in ('consultations', 'visits'):
                if 'owner_hash' not in [row['name'] for row in self.run(c, 'PRAGMA table_info('+table+')')]:
                    self.run(c, 'ALTER TABLE '+table+" ADD COLUMN owner_hash TEXT NOT NULL DEFAULT ''")
            self.crypto.initialize(c)
            # Analytics must never share a key with consultation requests.
            self.run(c, "UPDATE visits SET owner_hash='' WHERE owner_hash<>'' AND owner_hash IN (SELECT owner_hash FROM consultations WHERE owner_hash<>'')")
            self.run(c, "UPDATE consents SET owner_hash='' WHERE purpose='analytics' AND owner_hash<>'' AND owner_hash IN (SELECT owner_hash FROM consultations WHERE owner_hash<>'')")

    @staticmethod
    def owner_hash(token):
        if not isinstance(token, str) or not re.fullmatch(r'[0-9a-f]{64}', token):
            raise ValueError('A valid private deletion key is required.')
        return hashlib.sha256(token.encode()).hexdigest()

    def record_consent(self, token, purpose, decision, version, request_id=None, ident=None):
        if purpose not in ('analytics', 'consultation') or type(decision) is not bool:
            raise ValueError('Unsupported consent')
        from privacy_config import POLICY_VERSION
        if version != POLICY_VERSION:
            raise ValueError('Please reload the current privacy notice.')
        owner = self.owner_hash(token)
        with self.connection() as c:
            if purpose == 'analytics' and self.run(c, 'SELECT 1 FROM consultations WHERE owner_hash=?', (owner,)).fetchone():
                raise ValueError('Analytics must use a separate key.')
            self.run(c, 'INSERT INTO consents VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING',
                     (valid_id(ident) if ident else str(uuid.uuid4()), owner, request_id, purpose, int(decision), version, now()))

    def security_event(self, category, count=1):
        allowed = {'admin_login','admin_access','auth_failure','admin_logout','password_changed',
                   'request_view','attachment_download','data_deleted','retention_run','invalid_event'}
        if category not in allowed or type(count) is not int or not 1 <= count <= 10000:
            raise ValueError('Invalid security event')
        cutoff = (datetime.now(timezone.utc)-timedelta(minutes=15)).isoformat()
        with self.connection() as c:
            self.run(c, 'INSERT INTO security_events VALUES(?,?,?,?)', (str(uuid.uuid4()), category, now(), count))
            total = self.run(c, 'SELECT COALESCE(SUM(count),0) AS n FROM security_events WHERE category=? AND created_at>=?', (category, cutoff)).fetchone()['n']
            # No location/device fingerprints collected; thresholds are global.
            threshold = {'auth_failure':5, 'attachment_download':10, 'request_view':100, 'admin_login':5, 'invalid_event':20}.get(category)
            alert_category = category if category in ('password_changed','admin_login') else (category+'_spike' if threshold and total>=threshold else None)
            if alert_category and not self.run(c, 'SELECT 1 FROM security_alerts WHERE category=? AND created_at>=?', (alert_category,cutoff)).fetchone():
                self.run(c, 'INSERT INTO security_alerts VALUES(?,?,?,NULL)', (str(uuid.uuid4()),alert_category,now()))

    def pending_alerts(self):
        with self.connection() as c:
            return [dict(row) for row in self.run(c, 'SELECT * FROM security_alerts WHERE delivered_at IS NULL ORDER BY created_at LIMIT 20')]

    def mark_alert_delivered(self, ident):
        with self.connection() as c:
            self.run(c,'UPDATE security_alerts SET delivered_at=? WHERE id=?',(now(), valid_id(ident)))

    def security_summary(self):
        with self.connection() as c:
            return [dict(row) for row in self.run(c, 'SELECT category,created_at,count FROM security_events ORDER BY created_at DESC LIMIT 50')]

    def delete_owned_data(self, token):
        owner = self.owner_hash(token)
        with self.connection() as c:
            self.run(c,'BEGIN IMMEDIATE')
            self.run(c,'DELETE FROM attachments WHERE consultation_id IN (SELECT id FROM consultations WHERE owner_hash=?)',(owner,))
            self.run(c,'DELETE FROM consents WHERE owner_hash=?',(owner,))
            removed = self.run(c,'DELETE FROM consultations WHERE owner_hash=?',(owner,)).rowcount
            self.run(c,'DELETE FROM visits WHERE owner_hash=?',(owner,))
            changed = c.total_changes
        if changed:
            self.compact()
            self.security_event('data_deleted')
        return removed

    def delete_request(self, ident):
        ident = valid_id(ident)
        with self.connection() as c:
            self.run(c,'BEGIN IMMEDIATE')
            self.run(c,'DELETE FROM attachments WHERE consultation_id=?',(ident,))
            self.run(c,'DELETE FROM consents WHERE request_id=?',(ident,))
            self.run(c,'DELETE FROM consultations WHERE id=?',(ident,))
        self.compact()
        self.security_event('data_deleted')

    def compact(self):
        # No app-managed backup/cache of records exists. Cannot erase cloud snapshots,
        # other browser memory, exports or WhatsApp copies with SQLite commands.
        conn=sqlite3.connect(self.path,timeout=15,isolation_level=None)
        try:
            conn.execute('PRAGMA secure_delete=ON')
            conn.execute('VACUUM')
        finally:
            conn.close()

    def maintenance_due(self):
        cutoff=(datetime.now(timezone.utc)-timedelta(hours=24)).isoformat()
        with self.connection() as c:
            return not self.run(c,"SELECT 1 FROM security_events WHERE category='retention_run' AND created_at>=?",(cutoff,)).fetchone()

    @staticmethod
    def _archive_visits(c, cutoff):
        # Same transaction as expiry. A rolling cutoff can split a Riyadh day.
        c.execute("""INSERT INTO visit_history(day,total)
                     SELECT date(substr(created_at,1,19),'+3 hours') AS day, COUNT(*)
                     FROM visits WHERE created_at<? GROUP BY day
                     ON CONFLICT(day) DO UPDATE SET total=total+excluded.total""", (cutoff,))
        c.execute('DELETE FROM visits WHERE created_at<?', (cutoff,))
        c.execute("DELETE FROM consents WHERE purpose='analytics' AND created_at<?", (cutoff,))

    def purge_expired(self, policy):
        if not policy.approved:
            # A separate analytics approval must never expire other office records.
            with self.connection() as c:
                config = c.execute('SELECT days FROM analytics_control WHERE id=1').fetchone()
                if not config:
                    return False
                cutoff = (datetime.now(timezone.utc)-timedelta(days=config['days'])).isoformat()
                self._archive_visits(c, cutoff)
            self.security_event('retention_run')
            return True
        timestamp=datetime.now(timezone.utc)
        cutoff=lambda days:(timestamp-timedelta(days=days)).isoformat()
        with self.connection() as c:
            self.run(c,'BEGIN IMMEDIATE')
            self.run(c,'DELETE FROM attachments WHERE consultation_id IN (SELECT id FROM consultations WHERE created_at<?)',(cutoff(policy.requests_days),))
            self.run(c,'DELETE FROM consents WHERE request_id IN (SELECT id FROM consultations WHERE created_at<?)',(cutoff(policy.requests_days),))
            self.run(c,'DELETE FROM consultations WHERE created_at<?',(cutoff(policy.requests_days),))
            self._archive_visits(c, cutoff(policy.analytics_days))
            self.run(c,'DELETE FROM security_events WHERE created_at<?',(cutoff(policy.security_days),))
            self.run(c,'DELETE FROM security_alerts WHERE created_at<?',(cutoff(policy.security_days),))
            self.run(c,'DELETE FROM login_attempts WHERE created_at<?',(cutoff(1),))
            self.run(c,'DELETE FROM dsr_requests WHERE closed_at IS NOT NULL AND closed_at<?',(cutoff(policy.dsr_days),))
        self.compact()
        self.security_event('retention_run')
        return True

    @staticmethod
    def _verify_admin(candidate, bootstrap, row):
        if not isinstance(candidate, str) or len(candidate) > 1024:
            return False
        if row:
            digest = hashlib.pbkdf2_hmac('sha256', candidate.encode(), bytes.fromhex(row['salt']), 600000).hex()
            return hmac.compare_digest(digest, row['digest'])
        return len(bootstrap) >= 12 and hmac.compare_digest(candidate.encode(), bootstrap.encode())

    def admin_credential_version(self, bootstrap):
        with self.connection() as c:
            row = self.run(c, 'SELECT version FROM admin_credentials WHERE id=1').fetchone()
        return row['version'] if row else hashlib.sha256(bootstrap.encode()).hexdigest()

    def has_admin_password(self, bootstrap):
        with self.connection() as c:
            row = self.run(c, 'SELECT id FROM admin_credentials WHERE id=1').fetchone()
        return bool(row) or len(bootstrap) >= 12

    def verify_admin_password(self, candidate, bootstrap):
        with self.connection() as c:
            row = self.run(c, 'SELECT * FROM admin_credentials WHERE id=1').fetchone()
        return self._verify_admin(candidate, bootstrap, row)

    def change_admin_password(self, current, replacement, bootstrap):
        if not isinstance(replacement, str) or not 12 <= len(replacement) <= 1024:
            raise ValueError('Password must contain 12 to 1024 characters.')
        with self.connection() as c:
            self.run(c, 'BEGIN IMMEDIATE')
            row = self.run(c, 'SELECT * FROM admin_credentials WHERE id=1').fetchone()
            if not self._verify_admin(current, bootstrap, row):
                raise ValueError('Incorrect current password.')
            salt = secrets.token_bytes(32)
            digest = hashlib.pbkdf2_hmac('sha256', replacement.encode(), salt, 600000).hex()
            self.run(c, 'INSERT INTO admin_credentials(id,salt,digest,version) VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET salt=excluded.salt,digest=excluded.digest,version=excluded.version', (salt.hex(), digest, str(uuid.uuid4())))

    def settings(self, phone=''):
        with self.connection() as c:
            row = self.run(c, 'SELECT payload FROM office_settings WHERE id=1').fetchone()
        return {**DEFAULTS, 'whatsapp': phone, **(json.loads(row['payload']) if row else {})}

    def save_settings(self, data):
        payload = json.dumps(validate_settings(data), ensure_ascii=False)
        with self.connection() as c:
            self.run(c, 'INSERT INTO office_settings(id,payload) VALUES (1,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload', (payload,))

    def visit(self, event, secret):
        owner = self.owner_hash(event.get('owner_token'))
        if event.get('analytics_consent') is not True:
            raise ValueError('Analytics consent required')
        from privacy_config import POLICY_VERSION
        if event.get('policy_version') != POLICY_VERSION:
            raise ValueError('Current analytics notice required')
        event_id = valid_id(event['id'])
        visitor = valid_id(event['visitor'])
        digest = hmac.new(secret.encode(), visitor.encode(), hashlib.sha256).hexdigest()
        with self.connection() as c:
            if self.run(c, 'SELECT 1 FROM consultations WHERE owner_hash=?', (owner,)).fetchone():
                raise ValueError('Analytics must use a separate key.')
            self.run(c,'INSERT INTO consents VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING',(event_id,owner,None,'analytics',1,POLICY_VERSION,now()))
            self.run(c, 'INSERT INTO visits(id,visitor_hash,created_at,owner_hash) VALUES (?,?,?,?) ON CONFLICT(id) DO NOTHING', (event_id, digest, now(), owner))

    def request(self, event, kid=None):
        """Only this entry point accepts public consultation events."""
        allowed = {'kind','id','language','source','owner_token','policy_version','consent','nonce'}
        box = None
        if event.get('source') == 'form':
            allowed.add('box')
            box = event.get('box')
            validate_box(box, kid)
        if set(event) != allowed or event['kind'] != 'request' or event['id'] != valid_id(event['id']):
            raise ValueError('Invalid request envelope')
        return self._insert_request(event, box)

    def import_legacy_request(self, event):
        """Import trusted legacy records only. Public events use request."""
        return self._insert_request(event, None)

    def _insert_request(self, event, box):
        owner = self.owner_hash(event.get('owner_token'))
        from privacy_config import POLICY_VERSION
        if event.get('policy_version') != POLICY_VERSION:
            raise ValueError('Please accept the current privacy notice')
        ident = valid_id(event['id'])
        if event.get('consent') is not True:
            raise ValueError('Privacy notice acknowledgment required')
        source = event.get('source')
        if source not in ['form', 'whatsapp'] or event.get('language') not in ['ar', 'en']:
            raise ValueError('Invalid request type')
        legacy_form = source == 'form' and box is None
        service = text(event.get('service', ''), 200)
        name = text(event.get('name', ''), 120, legacy_form)
        mobile = text(event.get('mobile', ''), 30, legacy_form)
        email = text(event.get('email', ''), 254)
        subject = text(event.get('subject', ''), 200, legacy_form)
        details = text(event.get('details', ''), 4000, legacy_form)
        files = event.get('attachments', [])
        if not isinstance(files, list) or len(files) > MAX_ATTACHMENTS or (files and source != 'form'):
            raise ValueError('Invalid attachments')
        files = [attachment(item) for item in files]
        if legacy_form:
            if event.get('consent') is not True or len(name) < 2:
                raise ValueError('Your consent and name are required.')
            if not re.fullmatch(r'(?:0?5\d{8}|(?:\+?966)5\d{8})', mobile):
                raise ValueError('Invalid Saudi mobile number.')
            if not service or not re.fullmatch(r'[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+', email):
                raise ValueError('Invalid service or email.')
        timestamp = now()
        with self.connection() as c:
            if self.run(c, "SELECT 1 FROM visits WHERE owner_hash=? UNION SELECT 1 FROM consents WHERE purpose='analytics' AND owner_hash=?", (owner, owner)).fetchone():
                raise ValueError('Consultation requests must use a separate key.')
            values = (service, name, mobile, email, subject, details, '')
            sealed = [self.crypto.seal('consultations', ident, field, value)
                      for field, value in zip(FIELDS['consultations'], values)]
            inserted = self.run(c, """
                INSERT INTO consultations(id,created_at,updated_at,status,source,language,
                    service,name,mobile,email,subject,details,notes,owner_hash)
                VALUES (?,?,?,'open',?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING
            """, (ident, timestamp, timestamp, source, event['language'], *sealed, owner)).rowcount
            if inserted and box is not None:
                c.execute('INSERT INTO encrypted_forms(id,payload) VALUES (?,?)', (ident, json.dumps(box)))
            if inserted:
                self.run(c,'INSERT INTO consents VALUES(?,?,?,?,?,?,?)',(str(uuid.uuid4()),owner,ident,'consultation',1,POLICY_VERSION,timestamp))
            for filename, content in files if inserted else []:
                file_id = str(uuid.uuid4())
                self.run(c, 'INSERT INTO attachments(id,consultation_id,created_at,filename,content) VALUES (?,?,?,?,?)',
                         (file_id, ident, timestamp,
                          self.crypto.seal('attachments', file_id, 'filename', filename, ident),
                          self.crypto.seal('attachments', file_id, 'content', content, ident)))
        return ident

    def attachments(self, ident):
        with self.connection() as c:
            rows = self.run(c, 'SELECT * FROM attachments WHERE consultation_id=? ORDER BY created_at', (valid_id(ident),))
            files = [self.crypto.open_row('attachments', row) for row in rows]
            files.sort(key=lambda item: (item['created_at'], item['filename']))
            return [{k: item[k] for k in ('id', 'filename', 'content')} for item in files]

    def encrypted_page(self, offset=0):
        with self.connection() as c:
            rows = c.execute('''SELECT c.id, c.created_at, c.language, c.status, e.payload, e.notes, e.revision
                FROM consultations c JOIN encrypted_forms e ON c.id=e.id
                ORDER BY c.created_at DESC, c.id LIMIT 50 OFFSET ?''', (offset,))
            return [dict(row, payload=json.loads(row['payload']),
                         notes=json.loads(row['notes']) if row['notes'] else None) for row in rows]

    def encrypted_count(self):
        with self.connection() as c:
            return c.execute('SELECT count(*) FROM encrypted_forms').fetchone()[0]

    def save_encrypted(self, ident, status, notes, revision):
        ident = valid_id(ident)
        if status not in ('open','closed') or type(revision) is not int:
            raise ValueError('Invalid update')
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row = c.execute('SELECT payload FROM encrypted_forms WHERE id=? AND revision=?',
                            (ident, revision)).fetchone()
            if not row:
                raise ValueError('Refresh before saving')
            validate_box(notes, json.loads(row[0])['kid'])
            c.execute('UPDATE encrypted_forms SET notes=?, revision=revision+1 WHERE id=?',
                      (json.dumps(notes), ident))
            c.execute('UPDATE consultations SET status=?,updated_at=? WHERE id=?', (status, now(), ident))

    def requests(self, limit=50, query='', status='All'):
        if not 1 <= limit <= 50 or status not in ('All','Open','Closed'):
            raise ValueError('Invalid query')
        needle = query.casefold()
        matches = []
        with self.connection() as c:
            rows = self.run(c, "SELECT * FROM consultations WHERE id NOT IN (SELECT id FROM encrypted_forms) AND (?='All' OR status=?) ORDER BY created_at DESC",
                            (status, status.lower()))
            for row in rows:
                item = self.crypto.open_row('consultations', row)
                if needle and needle not in ' '.join(item[k] for k in ('name','mobile','service','subject')).casefold():
                    continue
                matches.append(item)
                if len(matches) == limit:
                    break
        return matches

    def update_request(self, ident, status, notes):
        if status not in ['open', 'closed']:
            raise ValueError('Invalid status')
        ident = valid_id(ident)
        sealed = self.crypto.seal('consultations', ident, 'notes', text(notes, 5000))
        with self.connection() as c:
            self.run(c, 'UPDATE consultations SET status=?,notes=?,updated_at=? WHERE id=? AND id NOT IN (SELECT id FROM encrypted_forms)', (status, sealed, now(), ident))

    def analytics_enabled(self, policy):
        from privacy_config import POLICY_VERSION
        with self.connection() as c:
            row = c.execute('SELECT * FROM analytics_control WHERE id=1').fetchone()
        if row is None:
            return policy.approved
        return bool(row['enabled']) and (row['version'], row['provider'], row['country'], row['days']) == (
            POLICY_VERSION, policy.provider, policy.country, policy.analytics_days)

    def set_analytics(self, policy, enabled):
        from privacy_config import POLICY_VERSION
        if type(enabled) is not bool:
            raise ValueError('Invalid analytics choice')
        with self.connection() as c:
            c.execute('''INSERT OR REPLACE INTO analytics_control
                         (id,enabled,version,provider,country,days,updated_at) VALUES (1,?,?,?,?,?,?)''',
                      (enabled, POLICY_VERSION, policy.provider, policy.country, policy.analytics_days, now()))

    def visit_report(self, start, end):
        """Riyadh calendar dates, inclusive. Count browsers across the whole period."""
        if start > end:
            raise ValueError('Invalid date range')
        zone = timezone(timedelta(hours=3))

        def boundary(day):
            return datetime.combine(day, datetime.min.time(), tzinfo=zone).astimezone(timezone.utc).isoformat()

        today = datetime.now(zone).date()
        with self.connection() as c:
            c.execute('BEGIN')
            bounds = (boundary(start), boundary(end + timedelta(days=1)))
            daily = c.execute("""SELECT substr(datetime(substr(created_at,1,19),'+3 hours'),1,10) AS day,
                                  COUNT(*) AS n FROM visits WHERE created_at>=? AND created_at<?
                                  GROUP BY day ORDER BY day""", bounds)
            counts = {r['day']:r['n'] for r in daily}
            history = c.execute("SELECT day,total FROM visit_history WHERE day BETWEEN ? AND ?",
                                (start.isoformat(),end.isoformat())).fetchall()
            for row in history:
                counts[row['day']] = counts.get(row['day'], 0) + row['total']
            browsers = None if history else c.execute('SELECT COUNT(DISTINCT visitor_hash) FROM visits WHERE created_at>=? AND created_at<?',
                                 bounds).fetchone()[0]
            today_count = c.execute('SELECT COUNT(*) FROM visits WHERE created_at>=? AND created_at<?',
                                    (boundary(today),boundary(today+timedelta(days=1)))).fetchone()[0]
        return dict(daily=counts, visits=sum(counts.values()), visitors=browsers, today=today_count)

    def metrics(self):
        with self.connection() as c:
            counts = dict(self.run(c, "SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN status='open' THEN 1 ELSE 0 END),0) AS open, COALESCE(SUM(CASE WHEN status='closed' THEN 1 ELSE 0 END),0) AS closed FROM consultations").fetchone())
            counts.update(dict(self.run(c, 'SELECT COUNT(*) AS visits, COUNT(DISTINCT visitor_hash) AS visitors FROM visits').fetchone()))
            counts['today'] = self.run(c, 'SELECT COUNT(*) AS n FROM visits WHERE created_at>=?', ((datetime.now(timezone(timedelta(hours=3))).replace(hour=0,minute=0,second=0,microsecond=0).astimezone(timezone.utc)).isoformat(),)).fetchone()['n']
            counts['daily'] = [dict(r) for r in self.run(c, "SELECT DATE(created_at,'+3 hours') AS day,COUNT(*) AS visits FROM visits GROUP BY DATE(created_at,'+3 hours') ORDER BY day DESC LIMIT 30").fetchall()]
        return counts

    def login_allowed(self):
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
        with self.connection() as c:
            self.run(c, 'DELETE FROM login_attempts WHERE created_at<?', (cutoff,))
            return self.run(c, 'SELECT COUNT(*) AS n FROM login_attempts').fetchone()['n'] < 10

    def login_failed(self):
        self.security_event('auth_failure')
        with self.connection() as c:
            self.run(c, 'INSERT INTO login_attempts(id,created_at) VALUES (?,?)', (str(uuid.uuid4()),now()))

    def login_succeeded(self):
        self.security_event('admin_login')
        with self.connection() as c:
            self.run(c, 'DELETE FROM login_attempts')

    # Data subject requests (PDPL Art. 4 and 21; Implementing Regulation Art. 3): 30 days, +30 with notice.
    DSR_TYPES = ('access', 'copy', 'correction', 'deletion', 'withdrawal')
    DSR_CHANNELS = ('email', 'phone', 'in_person', 'letter', 'whatsapp')

    def add_dsr(self, request_type, channel, requester_ref, notes=''):
        if request_type not in self.DSR_TYPES or channel not in self.DSR_CHANNELS:
            raise ValueError('Invalid request type or channel')
        return self._insert_dsr(str(uuid.uuid4()), request_type, channel, text(requester_ref, 120, True), notes)

    def submit_dsr(self, event):
        from privacy_config import POLICY_VERSION
        kind = event.get('request_type')
        if kind not in self.DSR_TYPES or event.get('policy_version') != POLICY_VERSION or event.get('acknowledged') is not True:
            raise ValueError('Invalid privacy request')
        name = text(event.get('name'), 120, True)
        mobile = text(event.get('mobile'), 30, True)
        if len(name) < 2 or not re.fullmatch(r'(?:0?5[0-9]{8}|(?:\+?966)5[0-9]{8})', mobile):
            raise ValueError('Invalid contact details')
        # Keep the original message separate from editable staff notes.
        contact = json.dumps(dict(name=name, mobile=mobile, details=text(event.get('details',''),1000),
                                  policy_version=POLICY_VERSION), ensure_ascii=False)
        return self._insert_dsr(valid_id(event.get('id')), kind, 'website', contact, '')

    def _insert_dsr(self, ident, request_type, channel, requester_ref, notes):
        received = datetime.now(timezone.utc)
        with self.connection() as c:
            self.run(c, "INSERT INTO dsr_requests(id,received_at,request_type,channel,requester_ref,due_at,status,notes,extension_reason) VALUES (?,?,?,?,?,?,'open',?,?)",
                     (ident, received.isoformat(), request_type, channel,
                      self.crypto.seal('dsr_requests', ident, 'requester_ref', requester_ref),
                      (received + timedelta(days=30)).isoformat(),
                      self.crypto.seal('dsr_requests', ident, 'notes', text(notes, 2000)),
                      self.crypto.seal('dsr_requests', ident, 'extension_reason', '')))
        return ident

    def dsr_requests(self, limit=100, offset=0):
        with self.connection() as c:
            rows = self.run(c, """SELECT * FROM dsr_requests ORDER BY status='open' DESC, due_at ASC, id
                                  LIMIT ? OFFSET ?""", (int(limit),int(offset)))
            items = []
            for row in rows:
                item = self.crypto.open_row('dsr_requests', row)
                if item['channel'] == 'website':
                    contact = json.loads(item['requester_ref'])
                    item.update(requester_ref=contact['name'], mobile=contact['mobile'], details=contact['details'])
                items.append(item)
            return items

    def update_dsr(self, ident, status, identity_verified, notes, extend_reason=''):
        if status not in ('open', 'completed', 'refused') or type(identity_verified) is not bool:
            raise ValueError('Invalid status')
        ident = valid_id(ident)
        notes = text(notes, 2000)
        extend_reason = text(extend_reason, 500)
        with self.connection() as c:
            row = self.run(c, 'SELECT * FROM dsr_requests WHERE id=?', (ident,)).fetchone()
            if not row:
                raise ValueError('Request not found')
            if status == 'completed' and not identity_verified:
                raise ValueError('Verify the requester identity before completing the request.')
            if status == 'refused' and not notes:
                raise ValueError('Record the reason for refusal.')
            due, extended = row['due_at'], row['extended']
            if extend_reason and not extended:
                # The requester must be told before the original deadline, with reasons.
                due = (datetime.fromisoformat(row['received_at']) + timedelta(days=60)).isoformat()
                extended = 1
            closed = now() if status != 'open' else None
            reason = self.crypto.seal('dsr_requests', ident, 'extension_reason', extend_reason) if extend_reason else None
            self.run(c, 'UPDATE dsr_requests SET status=?,identity_verified=?,notes=?,due_at=?,extended=?,extension_reason=COALESCE(?,extension_reason),closed_at=? WHERE id=?',
                     (status, int(identity_verified), self.crypto.seal('dsr_requests', ident, 'notes', notes),
                      due, extended, reason, closed, ident))
