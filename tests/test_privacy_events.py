"""Exercise server-side event gates with Streamlit's renderer and fake component events."""
import sys
from pathlib import Path
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from streamlit.testing.v1 import AppTest
from store_fixture import TestStore
from test_privacy import event,TOKEN_A


class PrivacyEventTests(unittest.TestCase):
    def harness(self,folder,approved):
        root=Path(__file__).resolve().parents[1]
        script=Path(folder)/'event_harness.py'
        db=str(Path(folder)/'data.sqlite3')
        script.write_text(f'''
import sys, runpy
from unittest.mock import patch
sys.path.insert(0,{str(root)!r})
import streamlit as st
from store_fixture import TestStore
store=TestStore({db!r})
def fake_component(*args,**kwargs):
    def render(**kwargs):
        value=st.session_state.get('test_payload')
        return dict(value,nonce=kwargs['nonce']) if value else None
    return render
st.cache_resource.clear()
with patch('storage.Store',lambda **kwargs:store),patch('streamlit.components.v1.declare_component',fake_component),patch.object(st,'secrets',{{'PRIVACY_CONFIGURATION_APPROVED':{str(approved).lower()!r}}}):
    runpy.run_path({str(root/'app.py')!r},run_name='__main__')
''')
        return AppTest.from_file(str(script),default_timeout=30),TestStore(db)

    def test_unapproved_collection_rejected_but_deletion_allowed(self):
        with tempfile.TemporaryDirectory() as folder:
            app,store=self.harness(folder,False)
            record=event();record['kind']='request';record['attachments']=[]
            app.session_state['test_payload']=record
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(store.requests(),[])
            self.assertFalse(app.session_state['receipt']['ok'])
            # Older records can still be erased when public collection is disabled.
            store.import_legacy_request(event())
            import uuid
            app.session_state['test_payload']=dict(kind='delete_data',id=str(uuid.uuid4()),owner_token=TOKEN_A,confirmed=True)
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(app.session_state['receipt']['ok'])
            self.assertEqual(store.requests(),[])

    def test_privacy_request_requires_approval(self):
        import uuid
        for approved in (False,True):
            with tempfile.TemporaryDirectory() as folder:
                app,store=self.harness(folder,approved)
                app.session_state['test_payload']=dict(kind='privacy_request',id=str(uuid.uuid4()),
                    request_type='access',name='Test customer',mobile='0551234567',acknowledged=True,
                    policy_version=event()['policy_version'])
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state['receipt']['ok'],approved)
                self.assertEqual(len(store.dsr_requests()),int(approved))

    def test_new_document_upload_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            app,store=self.harness(folder,True)
            record=event();record['kind']='request'
            app.session_state['test_payload']=record
            app.run()
            self.assertFalse(app.exception)
            self.assertFalse(app.session_state['receipt']['ok'])
            self.assertEqual(store.requests(),[])

    def test_plaintext_submission_rejected_even_when_approved(self):
        with tempfile.TemporaryDirectory() as folder:
            app,store=self.harness(folder,True)
            record=event();record['kind']='request';record['attachments']=[]
            app.session_state['test_payload']=record
            app.run()
            self.assertFalse(app.exception)
            self.assertFalse(app.session_state['receipt']['ok'])
            self.assertEqual(store.requests(),[])
            self.assertEqual(store.encrypted_count(),0)

    def test_approved_whatsapp_handoff_records_consent_once(self):
        with tempfile.TemporaryDirectory() as folder:
            app,store=self.harness(folder,True)
            record=event()
            payload={k:record[k] for k in ('id','language','owner_token','policy_version','consent')}
            app.session_state['test_payload']=dict(payload,kind='request',source='whatsapp')
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(app.session_state['receipt']['ok'])
            app.run()
            self.assertEqual(len(store.requests()),1)
            with store.connection() as c:
                self.assertEqual(c.execute('SELECT COUNT(*) FROM consents').fetchone()[0],1)

if __name__=='__main__':unittest.main()
