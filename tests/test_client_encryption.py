"""Server contract tests with opaque bytes. Browser integration uses real Web Crypto."""
import base64
import secrets
import tempfile
from pathlib import Path
import unittest

from test_privacy import event, TOKEN_A
from store_fixture import TestStore


def opaque(size):
    return base64.b64encode(secrets.token_bytes(size)).decode()


class ClientEncryptionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = TestStore(Path(directory.name)/'test.db')
        self.kid = opaque(32)
        self.box = dict(v=1, kid=self.kid, iv=opaque(12), wrapped=opaque(384), data=opaque(300))
        self.request = {k:v for k,v in event().items() if k in
                        ('id','language','source','owner_token','policy_version','consent')}
        self.request.update(kind='request',nonce='test',box=self.box)

    def test_rejects_unprotected_fields_and_malformed_envelopes(self):
        for change in [dict(name='leak'), dict(email='leak'), dict(source='whatsapp'),
                       dict(box=None),dict(box=dict(self.box,data='bad')),
                       dict(box=dict(self.box,kid=opaque(32))),dict(box=dict(self.box,details='leak'))]:
            with self.assertRaises(ValueError):
                self.store.request(dict(self.request,**change),self.kid)
        with self.assertRaises(ValueError):
            self.store.request(self.request)
        self.assertEqual(self.store.metrics()['total'],0)

    def test_edit_conflict_consent_and_deletion(self):
        ident = self.store.request(self.request,self.kid)
        self.store.request(self.request,self.kid)
        self.assertEqual(self.store.encrypted_count(),1)
        self.assertEqual(self.store.requests(),[])
        self.assertEqual(self.store.encrypted_page()[0]['payload'],self.box)
        with self.store.connection() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM consents').fetchone()[0],1)
        with self.assertRaises(ValueError):
            self.store.save_encrypted(ident,'closed','raw text',0)
        note = dict(self.box,data=opaque(88))
        self.store.save_encrypted(ident,'closed',note,0)
        with self.assertRaises(ValueError):
            self.store.save_encrypted(ident,'open',note,0)
        self.assertEqual(self.store.encrypted_page()[0]['notes'],note)
        self.store.delete_owned_data(TOKEN_A)
        self.assertEqual(self.store.encrypted_count(),0)
