import base64
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

from cryptography.exceptions import InvalidTag
from test_privacy import event, MARKER
from storage import Store
from store_fixture import TestStore
from field_encryption import FIELDS


class EncryptionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'db.sqlite3'

    def test_protected_columns_and_admin_search(self):
        store = TestStore(self.path)
        request = event()
        request['name'] = 'اسم تجريبي'
        ident = store.import_legacy_request(request)
        store.update_request(ident, 'closed', 'internal-note')
        dsr = store.add_dsr('access', 'email', 'personal-ref', 'initial-note')
        store.update_dsr(dsr, 'open', False, 'private-note', 'private-reason')
        with store.connection() as c:
            for table, fields in FIELDS.items():
                row = c.execute(f'SELECT * FROM {table}').fetchone()
                for field in fields:
                    self.assertIsInstance(row[field], bytes)
                if table == 'consultations':
                    self.assertNotEqual(row['subject'], row['details'])
        raw = self.path.read_bytes()
        for marker in (MARKER, request['name'], request['email'], request['mobile'], 'private.pdf',
                       'internal-note', 'personal-ref', 'private-note', 'private-reason', 'initial-note'):
            self.assertNotIn(marker.encode(), raw)
        reopened = TestStore(self.path)
        for term in ('تجريبي', '05830', 'general', MARKER.lower()):
            self.assertEqual(reopened.requests(query=term, status='Closed')[0]['notes'], 'internal-note')
        self.assertEqual(reopened.attachments(ident)[0]['content'], b'%PDF-' + MARKER.encode())
        self.assertEqual(reopened.dsr_requests()[0]['extension_reason'], 'private-reason')

    def test_key_and_tamper_fail_closed(self):
        for key in ('', None, 'invalid', 'YWJj'):
            with self.assertRaises(ValueError):
                Store(self.path, encryption_key=key)
        self.assertFalse(self.path.exists())
        store = TestStore(self.path)
        store.import_legacy_request(event())
        with self.assertRaises(InvalidTag):
            Store(self.path, encryption_key=base64.b64encode(secrets.token_bytes(32)))
        self.assertEqual(TestStore(self.path).requests()[0]['details'], MARKER)
        with store.connection() as c:
            c.execute('UPDATE consultations SET details=subject')
        with self.assertRaises(InvalidTag):
            store.requests()

    def test_interrupted_migration_can_retry(self):
        store = TestStore(self.path)
        item = event()
        with store.connection() as c:
            c.execute('DROP TABLE encryption_v1')
            c.execute("""INSERT INTO consultations
                (id,created_at,updated_at,status,source,language,service,name,mobile,email,subject,details)
                VALUES (:id,'a','b','open',:source,:language,:service,:name,:mobile,:email,:subject,:details)""", item)
            c.execute("INSERT INTO attachments VALUES ('file',?,'a','private.pdf',?)",
                      (item['id'], MARKER.encode()))
        with patch('field_encryption.FieldEncryption.seal', side_effect=[b'sealed'] * 7 + [RuntimeError]):
            with self.assertRaises(RuntimeError):
                TestStore(self.path)
        with store.connection() as c:
            self.assertEqual(c.execute('SELECT details FROM consultations').fetchone()[0], MARKER)
        upgraded = TestStore(self.path)
        self.assertNotIn(MARKER.encode(), self.path.read_bytes())
        self.assertEqual(upgraded.attachments(item['id'])[0]['content'], MARKER.encode())
        self.assertEqual(TestStore(self.path).requests()[0]['details'], MARKER)
