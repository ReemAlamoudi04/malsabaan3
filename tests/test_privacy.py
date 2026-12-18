"""Privacy behavior tested against isolated temporary databases, never production data."""
import base64
from dataclasses import replace
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from store_fixture import TestStore
from privacy_config import PrivacyConfig, POLICY_VERSION
from ai_privacy import send_to_ai, redact_identifiers, AIProcessingDisabled
from security_monitor import deliver_alerts

TOKEN_A='a'*64
TOKEN_B='b'*64
TOKEN_C='c'*64
MARKER='PRIVATE_RECORD_UNIQUE_821f'


def event(token=TOKEN_A):
    return dict(id=str(uuid.uuid4()),source='form',language='ar',name='Test name',
                mobile='0583077488',email='test@example.com',service='General',
                subject=MARKER,details=MARKER,consent=True,policy_version=POLICY_VERSION,
                owner_token=token,attachments=[dict(name='private.pdf',data=base64.b64encode(b'%PDF-'+MARKER.encode()).decode())])


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'db.sqlite3'
        self.store=TestStore(str(self.path))

    def count(self,table):
        with self.store.connection() as c:
            return c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]

    def test_owner_erasure_is_complete_and_isolated(self):
        self.store.import_legacy_request(event())
        other=event(TOKEN_B);other['details']='OTHER_RECORD';other['subject']='OTHER_RECORD';other['attachments']=[]
        self.store.import_legacy_request(other)
        visit=dict(id=str(uuid.uuid4()),visitor=str(uuid.uuid4()),owner_token=TOKEN_C,analytics_consent=True,policy_version=POLICY_VERSION)
        self.store.visit(visit,'a-private-salt')
        self.store.record_consent(TOKEN_C,'analytics',False,POLICY_VERSION)
        self.assertEqual(self.store.delete_owned_data(TOKEN_A),1)
        self.assertEqual(self.count('consultations'),1)
        self.assertEqual(self.count('attachments'),0)
        self.assertEqual(self.count('visits'),1)  # analytics uses its own key and is not linked
        self.store.delete_owned_data(TOKEN_C)
        self.assertEqual(self.count('visits'),0)
        with self.store.connection() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM consents WHERE owner_hash=?',(self.store.owner_hash(TOKEN_A),)).fetchone()[0],0)
        self.assertNotIn(MARKER.encode(),self.path.read_bytes())
        self.assertEqual(self.store.requests()[0]['id'],other['id'])
        self.assertEqual(self.store.delete_owned_data(TOKEN_A),0)  # retry safe

    def test_invalid_proof_and_missing_consent_are_rejected(self):
        with self.assertRaises(ValueError):self.store.delete_owned_data('0583077488')
        for field,value in [('owner_token',None),('consent',False),('policy_version','old')]:
            item=event();item[field]=value
            with self.assertRaises(ValueError):self.store.import_legacy_request(item)
        self.assertEqual(self.count('consultations'),0)

    def test_current_version_and_timestamp_stored_without_token(self):
        item=event();self.store.import_legacy_request(item);self.store.import_legacy_request(item)
        self.assertEqual(self.count('consultations'),1)
        self.assertEqual(self.count('consents'),1)
        with self.store.connection() as c:
            row=dict(c.execute('SELECT * FROM consents').fetchone())
            self.assertEqual(row['policy_version'],POLICY_VERSION)
            datetime.fromisoformat(row['created_at'])
            self.assertNotIn(TOKEN_A,str(row))

    def test_legacy_individual_erasure_deletes_blobs_and_consent(self):
        item=event();self.store.import_legacy_request(item)
        with self.store.connection() as c:c.execute("UPDATE consultations SET owner_hash='' WHERE id=?",(item['id'],))
        self.store.delete_request(item['id'])
        self.assertEqual(self.count('attachments'),0)
        self.assertEqual(self.count('consents'),0)
        self.assertEqual(self.count('consultations'),0)
        self.assertNotIn(MARKER.encode(),self.path.read_bytes())

    def test_retention_is_gated_and_removes_expired_data(self):
        old=event();self.store.import_legacy_request(old)
        recent=event(TOKEN_B);self.store.import_legacy_request(recent)
        earlier=(datetime.now(timezone.utc)-timedelta(days=31)).isoformat()
        with self.store.connection() as c:c.execute('UPDATE consultations SET created_at=? WHERE id=?',(earlier,old['id']))
        self.assertFalse(self.store.purge_expired(PrivacyConfig()))
        self.assertEqual(self.count('consultations'),2)
        self.assertTrue(self.store.purge_expired(replace(PrivacyConfig(),approved=True)))
        self.assertEqual(self.count('consultations'),1)
        self.assertEqual(self.count('attachments'),1)
        self.assertEqual(self.count('consents'),1)

    def test_auth_spikes_alert_and_are_pii_free(self):
        for _ in range(5):self.store.login_failed()
        pending=self.store.pending_alerts()
        self.assertEqual(len(pending),1)
        self.assertEqual(pending[0]['category'],'auth_failure_spike')
        self.assertNotIn('password',str(self.store.security_summary()))
        with self.assertRaises(ValueError):self.store.security_event('test@example.com')
        with patch('security_monitor.smtplib.SMTP_SSL') as smtp:
            self.assertFalse(deliver_alerts(self.store,lambda k,d='': d))
            smtp.assert_not_called()
        config={'SECURITY_ALERT_TO':'security@example.com','SMTP_HOST':'smtp.example.com','SMTP_FROM':'alerts@example.com','SMTP_PASSWORD':'test'}
        with patch('security_monitor.smtplib.SMTP_SSL') as smtp:
            self.assertTrue(deliver_alerts(self.store,lambda k,d='':config.get(k,d)))
            smtp.return_value.__enter__.return_value.send_message.assert_called_once()
        self.assertEqual(self.store.pending_alerts(),[])

    def test_failed_alert_delivery_stays_pending(self):
        self.store.security_event('admin_login')
        config={'SECURITY_ALERT_TO':'security@example.com','SMTP_HOST':'smtp.example.com','SMTP_FROM':'alerts@example.com','SMTP_PASSWORD':'test'}
        with patch('security_monitor.smtplib.SMTP_SSL',side_effect=OSError('private server detail')):
            with self.assertLogs('security_monitor',level='ERROR') as logs:
                self.assertFalse(deliver_alerts(self.store,lambda k,d='':config.get(k,d)))
            self.assertNotIn('private server detail',str(logs.output))
        self.assertEqual(len(self.store.pending_alerts()),1)

    def test_legacy_schema_migration_preserves_records_without_fake_consent(self):
        import sqlite3
        legacy=Path(self.tmp.name)/'legacy.sqlite3'
        with sqlite3.connect(legacy) as c:
            c.execute('CREATE TABLE consultations (id TEXT PRIMARY KEY,created_at TEXT,updated_at TEXT,status TEXT,source TEXT,language TEXT,service TEXT,name TEXT,mobile TEXT,email TEXT,details TEXT,notes TEXT)')
            c.execute('INSERT INTO consultations VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),'2026-11-01','2026-11-01','open','form','ar','General','Legacy','0583077488','legacy@example.com','Old request',''))
            c.execute('CREATE TABLE visits (id TEXT PRIMARY KEY,visitor_hash TEXT,created_at TEXT)')
        migrated=TestStore(str(legacy))
        self.assertEqual(migrated.requests()[0]['owner_hash'],'')
        self.assertEqual(migrated.requests()[0]['name'],'Legacy')
        with migrated.connection() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM consents').fetchone()[0],0)

    def test_ai_is_blocked_and_masking_is_defense_in_depth(self):
        with self.assertRaises(AIProcessingDisabled):send_to_ai('private text',consent=True)
        value=redact_identifiers('Test Name test@example.com +966583077488 1234567890',known_names=['Test Name'])
        for private in ['Test Name','test@example.com','966583077488','1234567890']:
            self.assertNotIn(private,value)


if __name__=='__main__':unittest.main()
