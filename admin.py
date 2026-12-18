"""Server-side password gate and admin-only dashboard."""
from pathlib import Path
import base64
import time
import pandas as pd
import streamlit as st


def show_admin(store, password, default_phone, get_secret=lambda key, default="": default):
    from security_monitor import deliver_alerts
    from privacy_config import PrivacyConfig
    policy = PrivacyConfig.load(get_secret)
    logo = Path(__file__).resolve().parent / 'website/assets/logo.svg'
    logo_data = base64.b64encode(logo.read_bytes()).decode('ascii')
    language = st.query_params.get('admin_lang', 'ar')
    if language not in ('ar', 'en'):
        language = 'ar'
    def tr(en, ar):
        return ar if language == 'ar' else en
    st.markdown('''<style>
    @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400;9..144,500&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
    :root{--admin-ink:#183756;--admin-deep:#10263d;--admin-bronze:#b68c66;--admin-paper:#f7f8fa;--admin-muted:#526577;--admin-rule:#c7d0d8}
    .stApp{background:var(--admin-paper);color:var(--admin-ink)}
    [data-testid="stHeader"]{background:var(--admin-paper)}
    [data-testid="stMainBlockContainer"]{max-width:1360px;padding:3rem clamp(1rem,4vw,4rem) 4rem}
    [data-testid="stMain"]{overflow-y:auto!important;overflow-x:hidden!important}
    .admin-brand{display:flex;align-items:center;justify-content:space-between;gap:32px;padding:24px 0 30px;border-bottom:1px solid var(--admin-bronze);margin-bottom:28px}
    .admin-brand img{display:block;width:154px;max-width:35%;height:auto}
    .admin-brand-name{text-align:right;line-height:1.8;color:var(--admin-ink);font-size:18px;font-weight:500}
    .admin-brand-name span{display:block;color:var(--admin-muted);font-size:13px;font-weight:400}
    .admin-heading{background:var(--admin-deep);padding:32px 36px;margin-bottom:20px;border-bottom:2px solid var(--admin-bronze)}
    .admin-heading h1{color:var(--admin-paper);font-size:clamp(30px,4vw,44px);font-weight:500;letter-spacing:-.025em;margin:0;padding:0;line-height:1.3}
    .admin-heading p{color:#bfccd8;font-size:15px;line-height:1.8;margin:12px 0 0}
    h1,h2,h3{color:var(--admin-ink);font-weight:500;letter-spacing:-.025em}
    [data-testid="stMetric"]{background:white;color:var(--admin-ink);padding:24px;border:1px solid var(--admin-rule);border-radius:0}
    [data-testid="stMetricLabel"]{color:var(--admin-muted)}
    [data-testid="stMetricValue"]{color:var(--admin-ink);font-variant-numeric:tabular-nums;font-weight:500}
    [data-testid="stForm"]{padding:24px;border:1px solid var(--admin-rule);border-radius:0;background:white}
    [data-baseweb="tab-list"]{gap:24px;border-bottom:1px solid var(--admin-rule)}
    [data-baseweb="tab"]{min-height:52px;color:var(--admin-muted);padding-inline:4px}
    [data-baseweb="tab"][aria-selected="true"]{color:var(--admin-ink);font-weight:600}
    [data-baseweb="tab-highlight"]{background:var(--admin-bronze)}
    [data-baseweb="input"],[data-baseweb="select"]>div,[data-baseweb="textarea"]{background:white;border-radius:0;border-color:var(--admin-rule)}
    .stButton button,.stLinkButton a,.stDownloadButton button,.stFormSubmitButton button{border-radius:0;min-height:44px;border-color:var(--admin-rule);color:var(--admin-ink)}
    button[kind="primary"],.stFormSubmitButton button{background:var(--admin-ink);color:var(--admin-paper);border-color:var(--admin-ink)}
    [data-testid="stAlert"]{border-radius:0}
    button:focus-visible,a:focus-visible{outline:2px solid var(--admin-bronze);outline-offset:3px}
    @media(max-width:600px){[data-testid="stMainBlockContainer"]{padding-top:2rem}.admin-brand{gap:16px;padding-block:16px}.admin-brand img{width:118px}.admin-brand-name{font-size:14px}.admin-brand-name span{font-size:12px}.admin-heading{padding:24px}.admin-heading h1{font-size:30px}[data-testid="stForm"]{padding:16px}[data-baseweb="tab-list"]{gap:12px}}
    .admin-logo{display:block;width:max-content;max-width:100%;padding:10px 0}
    .admin-logo img{height:128px;width:auto;max-width:100%;object-fit:contain}
    .admin-header-rule{height:1px;background:var(--admin-ink);margin:0 0 36px}
    .admin-heading{background:transparent;border:0;padding:12px 0 24px;margin:0}
    .admin-heading h1{color:var(--admin-ink);font-size:42px}
    .admin-heading p{color:var(--admin-muted);margin-top:12px}
    .login-heading{padding:0 0 22px}
    .login-heading h1{font-size:36px;line-height:1.5;margin:0 0 12px;padding:0}
    .login-heading p{color:var(--admin-muted);margin:0;font-size:16px}
    [data-testid="stForm"]:has(.login-heading){padding:36px;margin:16px 0 20px}
    [data-testid="stForm"]:has(.login-heading) input{min-height:48px}
    [data-baseweb="tab-list"]{gap:0;background:#edf1f5;padding:6px;border:1px solid var(--admin-rule);margin-block:24px}
    [data-baseweb="tab"]{flex:1;min-height:52px;padding:12px 20px;white-space:normal}
    [data-baseweb="tab"][aria-selected="true"]{background:var(--admin-ink);color:var(--admin-paper)}
    [data-baseweb="tab-highlight"]{display:none}
    [data-testid="stExpander"] summary{display:flex;align-items:center;gap:12px;direction:ltr}
    [data-testid="stExpander"] summary>[data-testid="stMarkdownContainer"]{flex:1}
    [data-testid="stExpander"] summary svg,[data-testid="stExpander"] summary [data-testid="stExpanderToggleIcon"]{flex-shrink:0;margin:0}
    .st-key-admin_language_toggle button{border:1px solid var(--admin-bronze);min-width:54px;min-height:46px;background:transparent}
    .st-key-admin_toolbar{border-block:1px solid var(--admin-rule);padding:16px 0;margin:0 0 24px}
    .admin-session{font-size:14px;font-weight:500;color:var(--admin-ink);margin:0 0 2px}
    .st-key-admin_toolbar [data-testid="stCaptionContainer"] p{margin:0;font-size:13px}
    .st-key-admin_toolbar>[data-testid="stVerticalBlock"]{gap:0}
    .st-key-admin_toolbar [data-testid="stHorizontalBlock"]{align-items:center}
    .st-key-admin_refresh button,.st-key-admin_signout button{min-height:44px;padding:10px 18px;font-size:14px;white-space:nowrap}
    .st-key-admin_refresh button{background:var(--admin-ink);border-color:var(--admin-ink);color:var(--admin-paper)}
    .st-key-admin_signout button{background:transparent;color:var(--admin-ink)}
    @media(min-width:701px){.st-key-admin_toolbar>[data-testid="stHorizontalBlock"]>[data-testid="stColumn"]:last-child,.st-key-admin_toolbar>[data-testid="stVerticalBlock"]>[data-testid="stHorizontalBlock"]>[data-testid="stColumn"]:last-child{flex:0 0 284px;width:284px}}
    @media(max-width:700px){.st-key-admin_toolbar [data-testid="stHorizontalBlock"]{flex-wrap:wrap}.st-key-admin_toolbar [data-testid="stColumn"]{min-width:0}.st-key-admin_toolbar>[data-testid="stHorizontalBlock"]>[data-testid="stColumn"],.st-key-admin_toolbar>[data-testid="stVerticalBlock"]>[data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{flex:1 1 100%;width:100%}}
    ::selection{background:#dce4eb;color:var(--admin-ink)}
    @media(max-width:700px){.admin-logo img{height:90px}[data-testid="stForm"]:has(.login-heading){padding:24px}[data-testid="stHorizontalBlock"]:has(.login-heading){flex-wrap:wrap}[data-testid="stHorizontalBlock"]:has(.login-heading)>[data-testid="stColumn"]{min-width:100%;flex:1 1 100%}[data-baseweb="tab"]{font-size:14px;padding:10px 8px}.admin-heading h1{font-size:32px}}
    </style>''', unsafe_allow_html=True)
    body_font = 'IBM Plex Sans Arabic' if language == 'ar' else 'IBM Plex Sans'
    display_font = 'IBM Plex Sans Arabic' if language == 'ar' else 'Fraunces'
    direction = 'rtl' if language == 'ar' else 'ltr'
    st.markdown(f'''<style>
    .stApp,.stApp input,.stApp textarea,.stApp button,.stApp select,.stApp p,.stApp label{{font-family:"{body_font}",sans-serif}}
    [data-testid="stMainBlockContainer"]{{direction:{direction}}}
    [data-testid="stExpander"] summary p{{direction:{direction};text-align:{"right" if language == "ar" else "left"}}}
    .admin-heading h1,h1,h2,h3{{font-family:"{display_font}",serif}}
    </style>''', unsafe_allow_html=True)
    brand, actions = st.columns([4,2], vertical_alignment='center')
    with brand:
        st.markdown(f'<a class="admin-logo" href="/" target="_self"><img src="data:image/svg+xml;base64,{logo_data}" alt="Mohammed Al Sabaan — محمد منصور السبعان"></a>', unsafe_allow_html=True)
    with actions:
        if st.button('EN' if language == 'ar' else 'عربي', key='admin_language_toggle', help=tr('Switch to Arabic', 'Switch to English')):
            st.query_params['admin_lang'] = 'en' if language == 'ar' else 'ar'
            st.rerun()
        st.link_button(tr('Return to website', 'العودة للموقع'), '/')
    st.markdown('<div class="admin-header-rule"></div>', unsafe_allow_html=True)
    credential_version = store.admin_credential_version(password)
    if st.session_state.get("admin_authenticated") and st.session_state.get("admin_credential_version") != credential_version:
        st.session_state.pop("admin_authenticated", None)
    if not store.has_admin_password(password):
        st.info(tr('Set ADMIN_PASSWORD in Streamlit Secrets to a password of at least 12 characters. The dashboard stays locked until then.', 'أضف ADMIN_PASSWORD في إعدادات Streamlit Secrets بكلمة مرور لا تقل عن 12 حرفًا لتفعيل لوحة الإدارة.'))
        return
    if time.time() - st.session_state.get('admin_seen', 0) > 1800:
        st.session_state.pop('admin_authenticated', None)
    if not st.session_state.get('admin_authenticated'):
        if st.session_state.pop('admin_password_changed', False):
            st.success(tr('Password updated. Sign in with your new password.', 'تم تحديث كلمة المرور. سجّل الدخول بكلمة المرور الجديدة.'))
        _, login, _ = st.columns([1,1.4,1])
        with login:
            with st.form('admin_login'):
                st.markdown(f'<div class="login-heading"><h1>{tr("Welcome back", "مرحبًا بعودتك")}</h1><p>{tr("Sign in to your Admin panel", "سجّل الدخول إلى لوحة الإدارة")}</p></div>', unsafe_allow_html=True)
                entered = st.text_input(tr('Admin password', 'كلمة مرور الإدارة'), type='password')
                submit = st.form_submit_button(tr('Sign in', 'تسجيل الدخول'), use_container_width=True, type='primary')
                st.caption(tr('Your session locks after 30 minutes of inactivity.', 'تُقفل جلستك بعد 30 دقيقة من عدم النشاط.'))
        st.caption(tr('Password help: contact the website administrator to reset your access.', 'للمساعدة في كلمة المرور، تواصل مع مسؤول الموقع لإعادة تعيينها.'))
        if submit:
            if not store.login_allowed():
                st.error(tr('Too many unsuccessful attempts. Please wait 15 minutes.', 'محاولات غير ناجحة كثيرة. يرجى الانتظار 15 دقيقة.'))
            elif store.verify_admin_password(entered, password):
                store.login_succeeded()
                deliver_alerts(store, get_secret)
                st.session_state.admin_authenticated = True
                st.session_state.admin_credential_version = credential_version
                st.session_state.admin_seen = time.time()
                st.rerun()
            else:
                store.login_failed()
                deliver_alerts(store, get_secret)
                st.error(tr('Incorrect password', 'كلمة المرور غير صحيحة'))
        return
    st.session_state.admin_seen = time.time()
    if not st.session_state.get('security_admin_access_logged'):
        store.security_event('admin_access')
        st.session_state.security_admin_access_logged = True
    alert_delivery_ready = deliver_alerts(store, get_secret)
    st.markdown(f'<section class="admin-heading"><h1>{tr("Admin panel", "لوحة الإدارة")}</h1><p>{tr("Consultations, visitor insights and office settings", "الاستشارات وإحصاءات الزيارة وإعدادات المكتب")}</p></section>', unsafe_allow_html=True)
    with st.container(key='admin_toolbar'):
        status_area, action_area = st.columns([3,2], vertical_alignment='center')
        with status_area:
            st.markdown(f'<p class="admin-session">{tr("Signed in", "تم تسجيل الدخول")}</p>', unsafe_allow_html=True)
            st.caption(tr('Session locks after 30 minutes of inactivity', 'تُقفل الجلسة بعد 30 دقيقة من عدم النشاط'))
        with action_area:
            refresh, signout = st.columns(2, gap='small')
            if refresh.button(tr('Refresh', 'تحديث'), key='admin_refresh', use_container_width=True):
                st.rerun()
            if signout.button(tr('Sign out', 'تسجيل الخروج'), key='admin_signout', use_container_width=True):
                st.session_state.pop('admin_authenticated', None)
                st.session_state.pop('admin_seen', None)
                for name in ('office_receipt','office_delete','office_token','office_page'):
                    st.session_state.pop(name, None)
                st.session_state.pop('security_admin_access_logged', None)
                store.security_event('admin_logout')
                st.rerun()
    metrics = store.metrics()
    cols = st.columns(3)
    for col,label,key in zip(cols,[tr('Received requests', 'الطلبات المستلمة'),tr('Open', 'المفتوحة'),tr('Closed', 'المغلقة')],['total','open','closed']):
        col.metric(label,metrics[key])
    requests_tab,dsr_tab,analytics_tab,settings_tab = st.tabs([tr('Consultations', 'الاستشارات'),tr('Data subject requests', 'طلبات أصحاب البيانات'),tr('Visitors', 'إحصاءات الزيارة'),tr('Office settings', 'إعدادات المكتب')])
    with requests_tab:
        st.caption(tr('Form submissions contain entered contact details. WhatsApp clicks record an enquiry handoff only; they do not confirm that a message was sent.', 'تحتوي طلبات الاستشارة على بيانات التواصل المُدخلة. تسجّل نقرات واتساب الانتقال للمحادثة فقط، ولا تؤكد إرسال رسالة.'))
        from client_encryption import recipient
        try:
            recipient(get_secret('CONSULTATION_PUBLIC_KEY').strip())
        except (ValueError, TypeError):
            st.warning(tr('Form submissions paused. Configure CONSULTATION_PUBLIC_KEY using the offline key generator.',
                          'إرسال النموذج متوقف. أضف CONSULTATION_PUBLIC_KEY من أداة إنشاء المفتاح المحلية.'))
        count = store.encrypted_count()
        if count:
            show_encrypted(store, count, language, password, tr)
            st.subheader(tr('Earlier requests and WhatsApp handoffs', 'الطلبات السابقة وإحالات واتساب'))
        st.caption(tr('Showing up to 50 matching requests. Search includes older requests. Bulk CSV export is disabled.', 'تُعرض حتى 50 نتيجة مطابقة، ويشمل البحث الطلبات الأقدم. تصدير CSV الجماعي معطّل.'))
        filter_col, search_col = st.columns([1,3])
        status = filter_col.selectbox(tr('Status filter', 'الحالة'), ['All','Open','Closed'], format_func=lambda v: tr(v, {'All':'الكل','Open':'مفتوحة','Closed':'مغلقة'}[v]))
        query = search_col.text_input(tr('Search name, phone, service or subject', 'ابحث بالاسم أو الجوال أو الخدمة أو الموضوع'), max_chars=100).strip().lower()
        shown = store.requests(limit=50, query=query, status=status)
        result_signature=tuple(row['id'] for row in shown)
        if shown and st.session_state.get('security_last_result_signature') != result_signature:
            store.security_event('request_view', count=len(shown))
            st.session_state.security_last_result_signature=result_signature
        if not shown:
            st.info(tr('No matching requests yet', 'لا توجد طلبات مطابقة'))
        else:
            table = pd.DataFrame(shown)[['id','created_at','name','mobile','service','source','status']]
            table['created_at'] = pd.to_datetime(table['created_at'], utc=True).dt.tz_convert('Asia/Riyadh').dt.strftime('%Y-%m-%d %H:%M')
            st.table(table.rename(columns={'id':tr('ID','الرقم'),'created_at':tr('Received (Riyadh)','تاريخ الاستلام (الرياض)'),'name':tr('Name','الاسم'),'mobile':tr('Phone','الجوال'),'service':tr('Service','الخدمة'),'source':tr('Source','المصدر'),'status':tr('Status','الحالة')}))
            lookup = {r['id']:r for r in shown}
            selected = st.selectbox(tr('Open a request', 'عرض الطلب'), list(lookup), format_func=lambda ident: f"{lookup[ident]['name'] or tr('WhatsApp enquiry','استفسار واتساب')} · {lookup[ident]['service'] or tr('General consultation','استشارة عامة')} · {ident[:8]}")
            row = lookup[selected]
            if st.session_state.get('security_last_request') != selected:
                store.security_event('request_view')
                st.session_state.security_last_request = selected
            st.subheader(row['name'] or tr('WhatsApp enquiry', 'استفسار واتساب'))
            for label,key in [(tr('Service','الخدمة'),'service'),(tr('Subject','الموضوع'),'subject'),(tr('Phone','الجوال'),'mobile'),(tr('Email','البريد الإلكتروني'),'email'),(tr('Language','اللغة'),'language'),(tr('Source','المصدر'),'source')]:
                st.text(f"{label}: {row[key] or tr('Not provided', 'غير متوفر')}")
            st.text(row['details'] or tr('No additional details provided.', 'لا توجد تفاصيل إضافية.'))
            for item in store.attachments(selected):
                if st.download_button(f"{tr('Download','تنزيل')}: {item['filename']}",item['content'],file_name=item['filename'],mime='application/octet-stream',key='attachment_'+item['id']):
                    store.security_event('attachment_download')
                    deliver_alerts(store, get_secret)
            with st.form('edit_'+selected):
                new_status = st.radio(tr('Request status', 'حالة الطلب'),['open','closed'],index=0 if row['status']=='open' else 1,horizontal=True, format_func=lambda v: tr(v.title(), 'مفتوح' if v == 'open' else 'مغلق'))
                notes = st.text_area(tr('Internal notes (admin only)', 'ملاحظات داخلية للإدارة فقط'),value=row['notes'],max_chars=5000)
                if st.form_submit_button(tr('Save request', 'حفظ الطلب')):
                    store.update_request(selected,new_status,notes)
                    st.rerun()
            delete_controls(store, selected, password, tr)
    with dsr_tab:
        show_dsr(store, tr)
    with analytics_tab:
        cols=st.columns(3)
        cols[0].metric(tr('Unique browsers', 'متصفحات فريدة'),metrics['visitors'])
        cols[1].metric(tr('Visits', 'الزيارات'),metrics['visits'])
        cols[2].metric(tr('Visits today (Riyadh)', 'زيارات اليوم (الرياض)'),metrics['today'])
        st.caption(tr('Only visitors who allow analytics are counted. Pseudonymous browser IDs kept separate from consultation requests; no IP addresses or browsing history are collected. A new tab counts as a visit. Clearing browser storage, private mode or another device can count the same person again. These are approximate visitor counts. Admin views are excluded.', 'تُحتسب زيارات الموافقين على الإحصاءات فقط، بمعرّفات متصفح مستعارة منفصلة عن طلبات الاستشارة، دون عناوين IP أو سجل تصفح. تُحتسب كل علامة تبويب جديدة زيارة، وقد يتكرر احتساب الشخص بعد مسح التخزين أو استخدام جهاز آخر. الأعداد تقريبية وتستثني زيارات الإدارة.'))
        if metrics['daily']:
            chart = pd.DataFrame(metrics['daily']).sort_values('day').set_index('day')
            st.bar_chart(chart,y='visits',color='#b68c66')
        else:
            st.info(tr('Visitor statistics will appear after the website is opened.', 'ستظهر الإحصاءات بعد زيارة الموقع والموافقة على الإحصاءات.'))
    with settings_tab:
        settings=store.settings(default_phone)
        if not settings.get('privacy_email') or not settings.get('license_number'):
            st.warning(tr('Add the privacy email, licence number and full address. The privacy policy shows “to be added” until you do.', 'أضف بريد الخصوصية ورقم الترخيص والعنوان الكامل؛ تظهر سياسة الخصوصية «يُضاف قريبًا» حتى تضيفها.'))
        st.caption(tr('Saved changes apply to new website loads. Refresh an already-open website to see the latest settings.', 'تُطبق التغييرات المحفوظة عند إعادة تحميل الموقع.'))
        with st.form('office_settings'):
            phone = st.text_input(tr('WhatsApp and contact number', 'رقم واتساب والتواصل'),value=settings['whatsapp'],max_chars=25,help=tr('Include country code, e.g. 966…', 'أدخل رمز الدولة مثل 966…'))
            ar,en=st.columns(2)
            address_ar=ar.text_input(tr('Address in Arabic','العنوان بالعربية'),value=settings['address_ar'],max_chars=300)
            address_en=en.text_input(tr('Address in English', 'العنوان بالإنجليزية'),value=settings['address_en'],max_chars=300)
            hours_ar=ar.text_input(tr('Working hours in Arabic','ساعات العمل بالعربية'),value=settings['hours_ar'],max_chars=300)
            hours_en=en.text_input(tr('Working hours in English', 'ساعات العمل بالإنجليزية'),value=settings['hours_en'],max_chars=300)
            lat=ar.number_input(tr('Latitude', 'خط العرض'),min_value=-90.0,max_value=90.0,value=float(settings['latitude']),format='%.7f')
            lng=en.number_input(tr('Longitude', 'خط الطول'),min_value=-180.0,max_value=180.0,value=float(settings['longitude']),format='%.7f')
            maps=st.text_input(tr('Google Maps directions link', 'رابط الاتجاهات في خرائط Google'),value=settings['maps_url'],max_chars=1000)
            privacy_email=ar.text_input(tr('Privacy email (shown in the privacy policy)', 'بريد الخصوصية (يظهر في سياسة الخصوصية)'),value=settings.get('privacy_email',''),max_chars=254)
            license_number=en.text_input(tr('Licence / commercial registration number', 'رقم الترخيص / السجل التجاري'),value=settings.get('license_number',''),max_chars=100)
            if st.form_submit_button(tr('Save office settings', 'حفظ إعدادات المكتب')):
                try:
                    store.save_settings(dict(whatsapp=phone,address_ar=address_ar,address_en=address_en,hours_ar=hours_ar,hours_en=hours_en,latitude=lat,longitude=lng,maps_url=maps,privacy_email=privacy_email.strip(),license_number=license_number.strip()))
                    st.success(tr('Office settings saved', 'تم حفظ إعدادات المكتب'))
                except (ValueError,TypeError):
                    st.error(tr('Check the phone number, privacy email, coordinates, text fields and HTTPS Google Maps link.', 'تحقق من رقم التواصل وبريد الخصوصية والإحداثيات والنصوص ورابط خرائط Google الآمن.'))

        st.subheader(tr('Change admin password', 'تغيير كلمة مرور الإدارة'))
        st.caption(tr('Use at least 12 characters. Changing your password signs out all admin sessions. This password is saved in demo storage; if storage resets, ADMIN_PASSWORD in Streamlit Secrets becomes active again.', 'استخدم 12 حرفًا على الأقل. يؤدي تغيير كلمة المرور إلى تسجيل خروج جلسات الإدارة. تُحفظ كلمة المرور في التخزين التجريبي؛ إذا مُسح التخزين، تعود كلمة ADMIN_PASSWORD الموجودة في Streamlit Secrets للعمل.'))
        with st.form('change_admin_password', clear_on_submit=True):
            current = st.text_input(tr('Current password', 'كلمة المرور الحالية'), type='password', key='admin_current_password')
            replacement = st.text_input(tr('New password', 'كلمة المرور الجديدة'), type='password', key='admin_new_password', max_chars=1024)
            confirmation = st.text_input(tr('Confirm new password', 'تأكيد كلمة المرور الجديدة'), type='password', key='admin_confirm_password', max_chars=1024)
            change = st.form_submit_button(tr('Change password', 'تغيير كلمة المرور'))
        if change:
            if not store.login_allowed():
                st.error(tr('Too many unsuccessful attempts. Please wait 15 minutes.', 'محاولات غير ناجحة كثيرة. انتظر 15 دقيقة.'))
            elif replacement != confirmation:
                st.error(tr('New passwords do not match.', 'كلمتا المرور الجديدتان غير متطابقتين.'))
            elif not 12 <= len(replacement) <= 1024:
                st.error(tr('Use at least 12 characters.', 'استخدم 12 حرفًا على الأقل.'))
            elif not store.verify_admin_password(current, password):
                store.login_failed()
                st.error(tr('Incorrect current password.', 'كلمة المرور الحالية غير صحيحة.'))
            else:
                store.change_admin_password(current, replacement, password)
                store.security_event('password_changed')
                deliver_alerts(store, get_secret)
                store.login_succeeded()
                st.session_state.pop('admin_authenticated', None)
                st.session_state['admin_password_changed'] = True
                st.rerun()

        with st.expander(tr('Storage information', 'معلومات التخزين')):
            st.write(tr('Stored here: consultation requests, uploaded attachments, internal notes, anonymous visit counts, office settings and the hashed password verifier.', 'المحفوظ هنا: طلبات الاستشارة والمرفقات والملاحظات الداخلية وإحصاءات الزيارة المجهولة وإعدادات المكتب وبصمة كلمة المرور المشفّرة.'))
            st.warning(tr('Demo storage may reset after a restart or redeployment. Use test data only.', 'قد تُحذف البيانات التجريبية عند إعادة التشغيل أو النشر. استخدم بيانات اختبار فقط.'))

        st.subheader(tr('Security monitoring', 'مراقبة الأمان'))
        if not alert_delivery_ready:
            st.warning(tr('Email alerts are not configured or delivery failed. Configure SECURITY_ALERT_TO and SMTP settings; pending alerts remain below.', 'تنبيهات البريد غير مهيأة أو تعذر إرسالها. اضبط SECURITY_ALERT_TO وإعدادات SMTP؛ تبقى التنبيهات المعلقة أدناه.'))
        if not policy.approved:
            st.warning(tr('Privacy configuration is unapproved. New public data collection is disabled. Approve retention and hosting disclosures in deployment settings.', 'إعدادات الخصوصية غير معتمدة. جمع البيانات العامة الجديدة معطّل إلى حين اعتماد مدد الاحتفاظ والإفصاح عن الاستضافة.'))
        st.write(tr('Pending security alerts', 'تنبيهات الأمان المعلقة'))
        st.table(store.pending_alerts())
        st.write(tr('Recent security events (no submitted content)', 'أحداث الأمان الأخيرة (دون محتوى الطلبات)'))
        st.table(store.security_summary())


def show_dsr(store, tr):
    """Log of privacy requests from individuals: 30-day deadline, identity check, every request recorded."""
    from datetime import datetime, timezone
    types = {'access': tr('Access to data', 'الاطلاع على البيانات'), 'copy': tr('Copy of data', 'نسخة من البيانات'),
             'correction': tr('Correction', 'تصحيح'), 'deletion': tr('Deletion', 'حذف'), 'withdrawal': tr('Withdraw consent', 'سحب الموافقة')}
    channels = {'email': tr('Email', 'بريد إلكتروني'), 'phone': tr('Phone', 'هاتف'), 'in_person': tr('In person', 'حضوريًا'),
                'letter': tr('Letter', 'خطاب'), 'whatsapp': 'WhatsApp'}
    statuses = {'open': tr('Open', 'مفتوح'), 'completed': tr('Completed', 'مكتمل'), 'refused': tr('Refused (with reason)', 'مرفوض (مع السبب)')}
    st.caption(tr('Record every privacy request, including phone and in-person ones. Respond within 30 days. You may extend once by 30 more days only if you tell the requester the reason before the first deadline. Verify identity before sharing or deleting anything. See DSR_PROCEDURE.md.',
                  'سجّل كل طلب خصوصية، بما فيها الطلبات الهاتفية والحضورية. الرد خلال 30 يومًا، ويجوز التمديد مرة واحدة 30 يومًا إضافية بشرط إبلاغ مقدم الطلب بالسبب قبل انتهاء المهلة الأولى. تحقق من الهوية قبل مشاركة أي بيانات أو حذفها. راجع DSR_PROCEDURE.md.'))
    with st.form('dsr_new', clear_on_submit=True):
        a, b = st.columns(2)
        kind = a.selectbox(tr('Request type', 'نوع الطلب'), list(types), format_func=types.get)
        channel = b.selectbox(tr('Received via', 'وسيلة الاستلام'), list(channels), format_func=channels.get)
        ref = st.text_input(tr('Requester reference (name or consultation ID only)', 'مرجع مقدم الطلب (الاسم أو رقم الاستشارة فقط)'), max_chars=120)
        notes = st.text_area(tr('Notes (no ID numbers or case details)', 'ملاحظات (دون أرقام هوية أو تفاصيل القضية)'), max_chars=2000)
        if st.form_submit_button(tr('Log request', 'تسجيل الطلب')):
            try:
                store.add_dsr(kind, channel, ref, notes)
                st.success(tr('Request logged. Deadline: 30 days from today.', 'تم تسجيل الطلب. المهلة: 30 يومًا من اليوم.'))
            except ValueError:
                st.error(tr('Enter the requester reference.', 'أدخل مرجع مقدم الطلب.'))
    rows = store.dsr_requests()
    if not rows:
        st.info(tr('No privacy requests logged yet.', 'لا توجد طلبات خصوصية مسجلة.'))
        return
    now = datetime.now(timezone.utc)
    def days_left(r):
        return (datetime.fromisoformat(r['due_at']) - now).days
    overdue = [r for r in rows if r['status'] == 'open' and days_left(r) < 0]
    if overdue:
        st.error(tr(f'{len(overdue)} open request(s) are past the deadline.', f'{len(overdue)} طلب مفتوح تجاوز المهلة.'))
    table = pd.DataFrame([{
        tr('Received', 'تاريخ الاستلام'): pd.to_datetime(r['received_at']).tz_convert('Asia/Riyadh').strftime('%Y-%m-%d'),
        tr('Type', 'النوع'): types[r['request_type']], tr('Requester', 'مقدم الطلب'): r['requester_ref'],
        tr('Identity verified', 'تم التحقق من الهوية'): tr('Yes', 'نعم') if r['identity_verified'] else tr('No', 'لا'),
        tr('Due', 'المهلة'): pd.to_datetime(r['due_at']).tz_convert('Asia/Riyadh').strftime('%Y-%m-%d') + (tr(' (extended)', ' (ممدّدة)') if r['extended'] else ''),
        tr('Days left', 'الأيام المتبقية'): days_left(r) if r['status'] == 'open' else '—',
        tr('Status', 'الحالة'): statuses[r['status']]} for r in rows])
    st.table(table)
    lookup = {r['id']: r for r in rows}
    selected = st.selectbox(tr('Update a request', 'تحديث طلب'), list(lookup), format_func=lambda i: f"{types[lookup[i]['request_type']]} · {lookup[i]['requester_ref']} · {i[:8]}")
    row = lookup[selected]
    with st.form('dsr_edit_' + selected):
        verified = st.checkbox(tr('Identity verified', 'تم التحقق من الهوية'), value=bool(row['identity_verified']))
        status = st.radio(tr('Status', 'الحالة'), list(statuses), index=list(statuses).index(row['status']), format_func=statuses.get, horizontal=True)
        extend = '' if row['extended'] else st.text_input(tr('Extend by 30 days: reason sent to the requester', 'تمديد 30 يومًا: السبب المُبلَّغ لمقدم الطلب'), max_chars=500)
        notes = st.text_area(tr('Notes / outcome (required if refused)', 'ملاحظات / النتيجة (إلزامية عند الرفض)'), value=row['notes'], max_chars=2000)
        if st.form_submit_button(tr('Save', 'حفظ')):
            try:
                store.update_dsr(selected, status, verified, notes, extend)
                st.rerun()
            except ValueError as error:
                st.error(tr(str(error), {'Verify the requester identity before completing the request.': 'تحقق من هوية مقدم الطلب قبل إكمال الطلب.',
                                        'Record the reason for refusal.': 'سجّل سبب الرفض.'}.get(str(error), 'تعذر الحفظ.')))
    if row['request_type'] in ('deletion', 'withdrawal'):
        st.caption(tr('To delete, open the Consultations tab, find the request and use “Permanently delete”. Also delete any WhatsApp chats, emails or downloaded files.',
                      'للحذف: افتح تبويب الاستشارات، وابحث عن الطلب، واستخدم «حذف هذا الطلب نهائيًا». واحذف أيضًا محادثات واتساب والرسائل والملفات المنزّلة.'))


def delete_controls(store, selected, password, tr):
    with st.expander(tr('Permanently delete this request', 'حذف هذا الطلب نهائيًا')):
        st.caption(tr('Verify the requester’s identity before deleting. Removes the request, notes, attachments and linked consent. External copies require separate follow-up.', 'تحقق من هوية مقدم الطلب قبل الحذف. يُحذف الطلب والملاحظات والمرفقات والموافقة المرتبطة به. النسخ الخارجية تتطلب متابعة منفصلة.'))
        with st.form('delete_request_'+selected):
            delete_password=st.text_input(tr('Confirm admin password','تأكيد كلمة مرور الإدارة'),type='password')
            delete_confirmation=st.checkbox(tr('Identity verified; permanently delete this request','تم التحقق من الهوية؛ احذف هذا الطلب نهائيًا'))
            delete_submit=st.form_submit_button(tr('Delete permanently','الحذف نهائيًا'))
        if delete_submit:
            if not store.login_allowed():
                st.error(tr('Too many attempts. Wait 15 minutes.','محاولات كثيرة. انتظر 15 دقيقة.'))
            elif not delete_confirmation:
                st.error(tr('Confirm deletion first.','يرجى تأكيد الحذف.'))
            elif not store.verify_admin_password(delete_password,password):
                store.login_failed()
                st.error(tr('Incorrect password.','كلمة المرور غير صحيحة.'))
            else:
                store.delete_request(selected)
                st.session_state.pop('security_last_request',None)
                st.rerun()


def show_encrypted(store, count, language, password, tr):
    import streamlit.components.v1 as components
    st.subheader(tr('Encrypted consultations', 'الاستشارات المشفّرة'))
    page = 1
    if count > 50:
        page = st.number_input(tr('Page (50 requests each)', 'الصفحة (٥٠ طلبًا لكل صفحة)'),
                               min_value=1, max_value=(count+49)//50, step=1)
    rows = store.encrypted_page((page-1)*50)
    ids = {row['id'] for row in rows}
    signature = tuple(row['id'] for row in rows)
    if signature != st.session_state.get('office_page'):
        store.security_event('request_view', count=len(rows))
        st.session_state.office_page = signature
    viewer = components.declare_component('office_reader', path=str(Path(__file__).parent/'website/secure'))
    event = viewer(rows=rows, language=language, receipt=st.session_state.get('office_receipt'),
                   key='office_reader', default=None)
    if (isinstance(event, dict) and event.get('id') in ids
            and event.get('token') != st.session_state.get('office_token')):
        st.session_state.office_token = event['token']
        ident = event['id']
        if event.get('action') == 'save':
            ok = False
            try:
                store.save_encrypted(ident, event.get('status'), event.get('notes'), event.get('revision'))
                ok = True
            except ValueError:
                store.security_event('invalid_event')
            st.session_state.office_receipt = dict(id=ident, ok=ok, token=event['token'])
            st.rerun()
        elif event.get('action') == 'delete':
            st.session_state.office_delete = ident
    selected = st.session_state.get('office_delete')
    if selected in ids:
        st.warning(tr('Confirm the request ID before deletion', 'تأكد من رقم الطلب قبل الحذف')+' · '+selected)
        if st.button(tr('Cancel deletion', 'إلغاء الحذف')):
            st.session_state.pop('office_delete', None)
            st.rerun()
        delete_controls(store, selected, password, tr)
