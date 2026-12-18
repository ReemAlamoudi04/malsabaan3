"""Analytics/consultation key separation, office privacy fields and the data subject request log."""
from dataclasses import replace
from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from storage import validate_settings, DEFAULTS
from store_fixture import TestStore
from privacy_config import PrivacyConfig, POLICY_VERSION
from test_privacy import event, TOKEN_A, TOKEN_C


def visit(token):
    return dict(id=str(uuid.uuid4()),visitor=str(uuid.uuid4()),owner_token=token,analytics_consent=True,policy_version=POLICY_VERSION)


class SeparationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=TestStore(str(Path(self.tmp.name)/'db.sqlite3'))


    def test_analytics_approval_and_expiry_are_independent(self):
        config = PrivacyConfig()
        self.assertFalse(self.store.analytics_enabled(config))
        self.store.set_analytics(config, True)
        self.assertTrue(self.store.analytics_enabled(config))
        self.assertFalse(self.store.analytics_enabled(replace(config, country='Another country')))
        self.assertFalse(self.store.analytics_enabled(replace(config, analytics_days=60)))
        self.store.visit(visit(TOKEN_C), 'salt')
        self.store.set_analytics(config, False)
        self.assertFalse(self.store.analytics_enabled(config))
        with self.store.connection() as c:
            c.execute("UPDATE visits SET created_at='2020-01-01'")
            c.execute("UPDATE consents SET created_at='2020-01-01'")
            c.execute("INSERT INTO security_events VALUES('keep','admin_login','2020-01-01',1)")
        self.assertTrue(self.store.purge_expired(config))
        with self.store.connection() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM visits").fetchone()[0], 0)
            self.assertEqual(c.execute("SELECT count(*) FROM consents").fetchone()[0], 0)
            self.assertEqual(c.execute("SELECT count(*) FROM security_events WHERE id='keep'").fetchone()[0], 1)

    def test_history_survives_both_expiry_paths(self):
        from datetime import date
        day = date(2020, 1, 2)
        config = PrivacyConfig()
        self.store.set_analytics(config, True)
        for n in (1, 2):
            self.store.visit(visit(TOKEN_C), 'salt')
            with self.store.connection() as c:
                c.execute("UPDATE visits SET created_at='2020-01-01T21:00:00+00:00'")
            policy = replace(config, approved=n == 2)
            self.store.purge_expired(policy)
            self.store.purge_expired(policy)
            report = self.store.visit_report(day, day)
            self.assertEqual(report['daily'], {day.isoformat(): n})
            self.assertIsNone(report['visitors'])
        self.store.visit(visit(TOKEN_C), 'salt')
        report = self.store.visit_report(day, datetime.now(timezone.utc).date()+timedelta(days=1))
        self.assertEqual(report['visits'], 3)
        self.assertIsNone(report['visitors'])

    def test_date_range_riyadh_and_distinct_browsers(self):
        from datetime import date
        start = date(2026, 10, 1)
        end = date(2026, 11, 30)
        with self.store.connection() as c:
            for i, (ts, browser) in enumerate([
                ('2026-09-30T20:59:59.999999+00:00','outside'),
                ('2026-09-30T21:00:00+00:00','one'),
                ('2026-10-01T20:59:59.999999+00:00','one'),
                ('2026-11-30T20:59:59+00:00','two'),
                ('2026-11-30T21:00:00+00:00','outside')
            ]):
                c.execute('INSERT INTO visits(id,visitor_hash,created_at,owner_hash) VALUES (?,?,?,?)',
                          (str(i),browser,ts,''))
        report = self.store.visit_report(start,end)
        self.assertEqual(report['daily'],{'2026-10-01':2,'2026-11-30':1})
        self.assertEqual((report['visits'],report['visitors']),(3,2))
        self.assertEqual(self.store.visit_report(start,start)['visitors'],1)
        with self.assertRaises(ValueError):
            self.store.visit_report(end,start)

    def test_office_number_formats(self):
        for phone in ['٠٥٥١٢٣٤٥٦٧','055 123 4567','+966 55 123 4567']:
            self.store.save_settings(dict(DEFAULTS,whatsapp=phone))
            self.assertEqual(self.store.settings('966500000000')['whatsapp'],'966551234567')
        with self.assertRaises(ValueError):
            self.store.save_settings(dict(DEFAULTS,whatsapp='000000000'))

    def test_analytics_cannot_reuse_a_consultation_key(self):
        item=event();item['attachments']=[];self.store.import_legacy_request(item)
        with self.assertRaises(ValueError):self.store.visit(visit(TOKEN_A),'salt')
        with self.assertRaises(ValueError):self.store.record_consent(TOKEN_A,'analytics',True,POLICY_VERSION)
        self.store.visit(visit(TOKEN_C),'salt')

    def test_consultation_cannot_reuse_an_analytics_key(self):
        self.store.visit(visit(TOKEN_C),'salt')
        item=event(TOKEN_C);item['attachments']=[]
        with self.assertRaises(ValueError):self.store.import_legacy_request(item)

    def test_existing_linked_rows_are_unlinked_on_startup(self):
        item=event();item['attachments']=[];self.store.import_legacy_request(item)
        owner=self.store.owner_hash(TOKEN_A)
        with self.store.connection() as c:
            c.execute("INSERT INTO visits(id,visitor_hash,created_at,owner_hash) VALUES (?,?,?,?)",(str(uuid.uuid4()),'h','2026-01-01T00:00:00+00:00',owner))
        TestStore(self.store.path)
        with self.store.connection() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM visits WHERE owner_hash=?',(owner,)).fetchone()[0],0)

    def test_privacy_email_and_licence_validation(self):
        base=dict(DEFAULTS,whatsapp='966583077488')
        ok=validate_settings(dict(base,privacy_email='privacy@example.com',license_number='12345'))
        self.assertEqual(ok['privacy_email'],'privacy@example.com')
        self.assertEqual(validate_settings(base)['privacy_email'],'')
        with self.assertRaises(ValueError):validate_settings(dict(base,privacy_email='not-an-email'))
        with self.assertRaises(ValueError):validate_settings(dict(base,license_number='x'*101))


class DSRTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=TestStore(str(Path(self.tmp.name)/'db.sqlite3'))

    def test_website_upgrade_and_encrypted_request(self):
        legacy = self.store.add_dsr('copy','phone','Old customer')
        with self.store.connection() as c:
            ddl = c.execute("SELECT sql FROM sqlite_master WHERE name='dsr_requests'").fetchone()[0]
            c.execute('ALTER TABLE dsr_requests RENAME TO previous')
            c.execute(ddl.replace(",'website'", ""))
            c.execute("INSERT INTO dsr_requests SELECT * FROM previous")
            c.execute("DROP TABLE previous")
        self.store.initialize()
        payload = dict(id=str(uuid.uuid4()),request_type='deletion',name='Website person',mobile='0551112223',
                       details='Original message',policy_version=POLICY_VERSION,acknowledged=True)
        for change in (dict(mobile='1'),dict(name=' '),dict(request_type='other'),dict(acknowledged=False),
                       dict(policy_version='old'),dict(details='a'*1001)):
            with self.assertRaises(ValueError):
                self.store.submit_dsr(dict(payload,**change))
        ident = self.store.submit_dsr(payload)
        rows = {r['id']:r for r in self.store.dsr_requests()}
        self.assertEqual(rows[legacy]['requester_ref'],'Old customer')
        row = rows[ident]
        self.assertEqual((row['channel'],row['status'],row['identity_verified']),('website','open',0))
        self.assertEqual(row['mobile'],payload['mobile'])
        self.store.update_dsr(ident,'open',False,'Staff notes')
        self.assertEqual(self.store.dsr_requests(1,1)[0]['details'],payload['details'])
        raw = Path(self.store.path).read_bytes()
        for key in ('name','mobile','details'):
            self.assertNotIn(payload[key].encode(),raw)

    def test_deadline_is_30_days_and_extension_60(self):
        ident=self.store.add_dsr('access','phone','Test person')
        row=self.store.dsr_requests()[0]
        received,due=datetime.fromisoformat(row['received_at']),datetime.fromisoformat(row['due_at'])
        self.assertEqual((due-received).days,30)
        self.store.update_dsr(ident,'open',False,'','Several requests received')
        row=self.store.dsr_requests()[0]
        self.assertEqual((datetime.fromisoformat(row['due_at'])-received).days,60)
        self.assertEqual(row['extended'],1)
        self.store.update_dsr(ident,'open',False,'','Another reason')  # only one extension
        self.assertEqual((datetime.fromisoformat(self.store.dsr_requests()[0]['due_at'])-received).days,60)

    def test_completion_requires_identity_and_refusal_requires_reason(self):
        ident=self.store.add_dsr('deletion','email','Test person')
        with self.assertRaises(ValueError):self.store.update_dsr(ident,'completed',False,'done')
        with self.assertRaises(ValueError):self.store.update_dsr(ident,'refused',True,'')
        self.store.update_dsr(ident,'completed',True,'Deleted request and WhatsApp chat')
        row=self.store.dsr_requests()[0]
        self.assertEqual(row['status'],'completed');self.assertIsNotNone(row['closed_at'])

    def test_invalid_input_rejected(self):
        for args in [('other','phone','x'),('access','fax','x'),('access','phone','')]:
            with self.assertRaises(ValueError):self.store.add_dsr(*args)

    def test_closed_requests_expire_after_retention(self):
        old=self.store.add_dsr('copy','letter','Old person');self.store.update_dsr(old,'completed',True,'sent')
        recent=self.store.add_dsr('copy','letter','Recent person')
        with self.store.connection() as c:
            c.execute('UPDATE dsr_requests SET closed_at=? WHERE id=?',((datetime.now(timezone.utc)-timedelta(days=800)).isoformat(),old))
        self.store.purge_expired(replace(PrivacyConfig(),approved=True))
        self.assertEqual([r['id'] for r in self.store.dsr_requests()],[recent])

if __name__=='__main__':unittest.main()
