"""Optional real Chrome integration check. Run with playwright installed, no external traffic."""
import base64
import json
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def run(browser, folder):
    context = browser.new_context()
    context.route('**/*', lambda route: route.continue_() if route.request.url.startswith(
        ('http://127.0.0.1:', 'file:', 'blob:')) else route.abort())
    page = context.new_page()
    page.set_default_timeout(10000)
    page.on('pageerror', lambda e: print('Page error', e))
    password = secrets.token_hex(18)
    page.goto((ROOT/'generate-office-key.html').as_uri())
    for field in ['#pass','#confirm']:
        page.fill(field,password)
    page.click('#generate')
    page.wait_for_selector('#download')
    with page.expect_download() as download:
        page.click('#download')
    private = folder/'test.private.json'
    download.value.save_as(private)
    config = page.input_value('#config')
    for module in ROOT.glob('*.py'):
        shutil.copy(module,folder)
    for stylesheet in ('admin_login.css','admin_dashboard.css'):
        shutil.copy(ROOT/stylesheet,folder)
    shutil.copytree(ROOT/'website',folder/'website')
    (folder/'.streamlit').mkdir()
    data_key = base64.b64encode(secrets.token_bytes(32)).decode()
    (folder/'.streamlit/secrets.toml').write_text(f'''{config}
DATA_ENCRYPTION_KEY="{data_key}"
ADMIN_PASSWORD="only-for-local-test"
PRIVACY_CONFIGURATION_APPROVED="true"
''')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    server=subprocess.Popen([sys.executable,'-m','streamlit','run','app.py','--server.headless=true',
        '--server.address=127.0.0.1',f'--server.port={port}','--browser.gatherUsageStats=false'],cwd=folder)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(url,timeout=1).close()
                break
            except OSError:
                time.sleep(.2)
        frames=[]
        page.on('websocket', lambda ws: ws.on('framesent', lambda data: frames.append(
            data if isinstance(data,bytes) else data.encode())))
        page.goto(url)
        site=page.frame_locator('iframe[title*="alsabaan_website"]')
        site.locator('#form').wait_for(state='attached')
        page.on('dialog',lambda dialog:dialog.accept())
        site.locator('body').evaluate('''async () => {
          window.open=()=>null;
          for(let i=0;!hostNonce&&i<100;i++)await new Promise(r=>setTimeout(r,50));
          if(!recipientKey || !privacyPolicy.approved)throw Error('Missing setup');
          const fields={name:'ClientMARK321',mobile:'0551234567',email:'mailMARK321@example.com',
            subject:'SubjectMARK321',details:'DetailsMARK321'};
          for(const [k,v] of Object.entries(fields))document.querySelector('#f-'+k).value=v;
          document.querySelector('#f-service').selectedIndex=1;
          document.querySelector('#f-consent').checked=true;
          const backup=recipientKey;
          recipientKey='';
          document.querySelector('#form').requestSubmit();
          if(enquiryBusy || eventQueue.some(item=>item.event.kind==='request'))throw Error('Unencrypted submission');
          recipientKey=backup;
          document.querySelector('#form').requestSubmit();
          for(let i=0;enquiryBusy&&i<100;i++)await new Promise(r=>setTimeout(r,50));
          if(!document.querySelector('#requestStatus a'))throw Error(document.querySelector('#requestStatus').textContent);
        }''')
        page.set_viewport_size({'width':390,'height':844})
        site.locator('#requestStatus .status-dismiss').click()
        if site.locator('#cookieReject').is_visible():
            site.locator('#cookieReject').click()
        site.locator('.ftr-legal a[href="#manage-data"]').click()
        site.locator('#dsrType').select_option('deletion')
        site.locator('#dsrName').fill('Privacy Test')
        site.locator('#dsrMobile').fill('٠٥٥١٢٣٤٥٦٨')
        site.locator('#dsrDetails').fill('Privacy sample message')
        site.locator('#dsrAck').check()
        assert site.locator('#manage-data').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        site.locator('#dsrSend').click()
        site.locator('#dsrStatus').wait_for()
        assert not site.locator('#dsrName').input_value(),site.locator('#dsrStatus').text_content()
        page.set_viewport_size({'width':1280,'height':850})
        page.goto(url+'/?admin=1&admin_lang=en')
        field = page.locator('input[type=password]').first
        field.fill('only-for-local-test')
        assert not page.locator('[data-testid="InputInstructions"]').first.is_visible()
        page.get_by_role('button', name='Show password text').click()
        assert page.locator('input[autocomplete=current-password]').get_attribute('type') == 'text'
        page.get_by_role('button', name='Hide password text').click()
        field.press('Enter')
        reader=page.frame_locator('iframe[title*="office_reader"]')
        def unlock():
            reader.locator('#file').set_input_files(private)
            reader.locator('#pass').fill(password)
            reader.locator('#unlock').click()
            reader.get_by_text('DetailsMARK321',exact=True).wait_for()
        reader.locator('#file').set_input_files(private)
        reader.locator('#pass').fill('incorrect')
        reader.locator('#unlock').click()
        reader.get_by_text('Check the file and passphrase.',exact=True).wait_for()
        unlock()
        reader.locator('#search').fill('ClientMARK')
        reader.locator('#notes').fill('NotesMARK321')
        reader.locator('#statusFilter').select_option('open')
        assert reader.locator('#notes').input_value()=='NotesMARK321'
        reader.locator('#statusFilter').select_option('all')
        reader.locator('#status').select_option('closed')
        reader.locator('#save').click()
        reader.get_by_text('Saved',exact=True).wait_for()
        reader.locator('#lock').click()
        assert 'DetailsMARK321' not in reader.locator('body').text_content()
        unlock()
        assert reader.locator('#notes').input_value()=='NotesMARK321'
        assert reader.locator('#status').input_value()=='closed'
        reader.locator('#remove').click()
        page.get_by_text('Confirm the request ID before deletion',exact=False).wait_for()
        page.set_viewport_size({'width':390,'height':844})
        for key in ['privacy','visits','settings','security','inbox']:
            page.locator('.st-key-go_'+key+' button').click()
            page.locator('.st-key-go_'+key+' button[kind=primary]').wait_for()
            if key == 'privacy':
                page.get_by_text('Mobile · 0551234568').wait_for()
                page.get_by_text('Requester message · Privacy sample message').wait_for()
                assert not page.get_by_text('Log a privacy request').count()
            assert page.locator('.st-key-navigation').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        reader.locator('#file').wait_for()
        page.locator('.st-key-admin_signout button').click()
        page.locator('input[autocomplete=current-password]').wait_for()
        assert not page.locator('.st-key-dashboard').count()
        assert len(frames)>4
        for marker in ['MARK321','0551234567',password,json.loads(private.read_text())['encrypted'][:60]]:
            assert marker.encode() not in b''.join(frames)
            assert marker.encode() not in (folder/'data/preview.sqlite3').read_bytes()
        print('Passed Chrome form, unlock, edit, lock, reopen, deletion prompt, WebSocket and SQLite checks')
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        chrome=p.chromium.launch(channel='chrome',headless=True)
        run(chrome,Path(tmp))
        chrome.close()
