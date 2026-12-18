"""Server-side password gate and admin-only dashboard."""

import base64
import time
from datetime import datetime, timedelta, timezone
from html import escape
from math import ceil
from pathlib import Path

import streamlit as st

RIYADH = timezone(timedelta(hours=3))


def show_admin(store, password, default_phone, get_secret=lambda key, default="": default):
    from privacy_config import PrivacyConfig
    from security_monitor import deliver_alerts

    policy = PrivacyConfig.load(get_secret)
    logo = Path(__file__).resolve().parent / "website/assets/logo.svg"
    logo_data = base64.b64encode(logo.read_bytes()).decode("ascii")
    language = st.query_params.get("admin_lang", "ar")
    if language not in ("ar", "en"):
        language = "ar"

    def tr(en, ar):
        return ar if language == "ar" else en

    st.markdown(
        """<style>
    @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400;9..144,500&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
    :root{--admin-ink:#183756;--admin-deep:#10263d;--admin-bronze:#b68c66;--admin-paper:#f7f8fa;--admin-muted:#526577;--admin-rule:#c7d0d8}
    .stApp{background:var(--admin-paper);color:var(--admin-ink)}
    [data-testid="stHeader"]{background:var(--admin-paper)}
    [data-testid="stMainBlockContainer"]{max-width:1360px;padding:3rem clamp(1rem,4vw,4rem) 4rem}
    [data-testid="stMain"]{overflow-y:auto!important;overflow-x:hidden!important}
    .stApp [data-testid="stForm"]{background:white}
    button:focus-visible,a:focus-visible{outline:2px solid var(--admin-bronze);outline-offset:3px}
    </style>""",
        unsafe_allow_html=True,
    )
    body_font = "IBM Plex Sans Arabic" if language == "ar" else "IBM Plex Sans"
    display_font = "IBM Plex Sans Arabic" if language == "ar" else "Fraunces"
    direction = "rtl" if language == "ar" else "ltr"
    st.markdown(
        f'''<style>
    .stApp,.stApp input,.stApp textarea,.stApp button,.stApp select,.stApp p,.stApp label{{font-family:"{body_font}",sans-serif}}
    [data-testid="stMainBlockContainer"]{{direction:{direction}}}
    [data-testid="stExpander"] summary p{{direction:{direction};text-align:{"right" if language == "ar" else "left"}}}
    .admin-heading h1,h1,h2,h3{{font-family:"{display_font}",serif}}
    </style>''',
        unsafe_allow_html=True,
    )
    credential_version = store.admin_credential_version(password)
    if (
        st.session_state.get("admin_authenticated")
        and st.session_state.get("admin_credential_version") != credential_version
    ):
        st.session_state.pop("admin_authenticated", None)
    if not store.has_admin_password(password):
        st.info(
            tr(
                "Set ADMIN_PASSWORD in Streamlit Secrets to a password of at least 12 characters. The dashboard stays locked until then.",
                "أضف ADMIN_PASSWORD في إعدادات Streamlit Secrets بكلمة مرور لا تقل عن 12 حرفًا لتفعيل لوحة الإدارة.",
            )
        )
        return
    if time.time() - st.session_state.get("admin_seen", 0) > 1800:
        st.session_state.pop("admin_authenticated", None)
    if not st.session_state.get("admin_authenticated"):
        photo = base64.b64encode((logo.parent / "legal-details.jpg").read_bytes()).decode("ascii")
        styles = Path(__file__).with_name("admin_login.css").read_text(encoding="utf-8")
        other = "en" if language == "ar" else "ar"
        st.markdown(
            f"<style>.office-photo{{--office-photo:url(data:image/jpeg;base64,{photo})}}{styles}</style>",
            unsafe_allow_html=True,
        )

        def authenticate():
            entered = st.session_state.pop("admin_login_input", "")
            if not store.login_allowed():
                st.session_state.login_error = tr(
                    "Too many unsuccessful attempts. Please wait 15 minutes.",
                    "محاولات غير ناجحة كثيرة. يرجى الانتظار 15 دقيقة.",
                )
            elif store.verify_admin_password(entered, password):
                store.login_succeeded()
                st.session_state.admin_authenticated = True
                st.session_state.admin_credential_version = credential_version
                st.session_state.admin_seen = time.time()
            else:
                store.login_failed()
                st.session_state.login_error = tr("Incorrect password", "كلمة المرور غير صحيحة")
            deliver_alerts(store, get_secret)

        with st.container(key="office_login"):
            st.markdown(
                f'''<div class="office-photo" aria-hidden="true"></div>
<nav class="office-links" dir="{direction}">
<a href="/" target="_self"><svg class="back-arrow" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 12h16m-7-7 7 7-7 7"/></svg>{tr("Back to website", "العودة للموقع")}</a>
<a href="?admin=1&amp;admin_lang={other}" target="_self" lang="{other}"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/></svg>{tr("العربية", "English")}</a>
</nav>''',
                unsafe_allow_html=True,
            )
            if st.session_state.pop("admin_password_changed", False):
                st.success(
                    tr(
                        "Password updated. Sign in with your new password.",
                        "تم تحديث كلمة المرور. سجّل الدخول بكلمة المرور الجديدة.",
                    )
                )
            with st.form("admin_login"):
                st.markdown(
                    f"""<div class="login-heading"><img src="data:image/svg+xml;base64,{logo_data}" alt="محمد منصور السبعان | Mohammed Mansour Alsabaan">
<h1>{tr("Office dashboard", "لوحة إدارة المكتب")}</h1>
<p>{tr("Sign in to manage consultation requests.", "سجّل الدخول لمتابعة طلبات الاستشارة.")}</p></div>""",
                    unsafe_allow_html=True,
                )
                st.text_input(
                    tr("Admin password", "كلمة مرور الإدارة"),
                    type="password",
                    autocomplete="current-password",
                    key="admin_login_input",
                )
                st.form_submit_button(
                    tr("Sign in", "تسجيل الدخول"), on_click=authenticate, use_container_width=True, type="primary"
                )
                st.markdown(
                    f"""<div class="office-time"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v3"/></svg>{tr("Session locks after 30 minutes of inactivity.", "تُقفل الجلسة بعد 30 دقيقة من عدم النشاط.")}</div>""",
                    unsafe_allow_html=True,
                )
            if error := st.session_state.pop("login_error", None):
                st.error(error)
        return
    st.session_state.admin_seen = time.time()
    if not st.session_state.get("security_admin_access_logged"):
        store.security_event("admin_access")
        st.session_state.security_admin_access_logged = True
    alert_delivery_ready = deliver_alerts(store, get_secret)
    dashboard(store, password, default_phone, get_secret, language, tr, logo_data, policy, alert_delivery_ready)


def page_header(title, subtitle, tr):
    with st.container(key="page_header"):
        heading, actions = st.columns([3, 1], vertical_alignment="center")
        heading.markdown(f'<h1>{title}</h1><p class="deck">{subtitle}</p>', unsafe_allow_html=True)
        with actions:
            st.button(tr("Refresh", "تحديث"), icon=":material/refresh:", key="admin_refresh")


def summary(items, closure=None):
    tiles = "".join(f"<div><dt>{escape(label)}</dt><dd>{number:,}</dd></div>" for label, number in items)
    if closure:
        label, done, total = closure
        rate = round(done * 100 / total) if total else None
        figure = f"{rate}%" if total else "—"
        tiles += (
            f'<div class="closure"><dt>{label}</dt><dd>{figure}</dd>'
            f'<svg aria-hidden="true" viewBox="0 0 44 44"><circle cx="22" cy="22" r="18"/>'
            f'<circle cx="22" cy="22" r="18" pathLength="100" stroke-dasharray="{rate or 0} 100"/></svg></div>'
        )
    st.markdown(f'<dl class="totals">{tiles}</dl>', unsafe_allow_html=True)


def section(title, description=""):
    st.markdown(
        f'<div class="section-title"><h2>{escape(title)}</h2>'
        + (f"<p>{escape(description)}</p>" if description else "")
        + "</div>",
        unsafe_allow_html=True,
    )


def empty(title, detail=""):
    st.markdown(
        f'<div class="empty"><strong>{escape(title)}</strong><div>{escape(detail)}</div></div>',
        unsafe_allow_html=True,
    )


def local_time(iso, date_only=False):
    return datetime.fromisoformat(iso).astimezone(RIYADH).strftime("%Y-%m-%d" if date_only else "%Y-%m-%d  %H:%M")


def records(title, headings, rows):
    # Escape every cell, including third-party names and request references.
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headings)
    body = []
    for values in rows:
        cells = []
        for label, value in zip(headings, values):
            tone, text = value if isinstance(value, tuple) else ("plain", value)
            cells.append(
                f'<td data-label="{escape(label)}"><bdi class="{tone}">{escape(str(text or "—"))}</bdi></td>'
            )
        body.append("<tr>" + "".join(cells) + "</tr>")
    st.markdown(
        f'<div class="ledger" tabindex="0"><table aria-label="{escape(title)}"><thead><tr>{head}</tr></thead>'
        f"<tbody>{''.join(body)}</tbody></table></div>",
        unsafe_allow_html=True,
    )


def show_visits(store, policy, tr):
    enabled = store.analytics_enabled(policy)
    if enabled:
        st.success(tr("Recording visits from consenting browsers.", "تسجيل الزيارات مفعّل للمتصفحات الموافقة فقط."))
    else:
        st.info(
            tr(
                "Recording is off. New visits will not be counted.",
                "تسجيل الزيارات متوقف. الزيارات الجديدة لا تُحتسب حاليًا.",
            )
        )
    with st.expander(tr("Manage visit recording", "إدارة تسجيل الزيارات")):
        st.caption(
            tr(
                f"Hosting · {policy.provider} · {policy.country}. Analytics and consent retention · {policy.analytics_days} days. This setting does not change consultation intake.",
                f"الاستضافة · {policy.provider} · {policy.country}. مدة الاحتفاظ بالإحصاءات والموافقات {policy.analytics_days} يومًا. تغيير هذا الخيار لا يؤثر على استقبال الاستشارات.",
            )
        )
        with st.form("visit_control_" + str(enabled), clear_on_submit=True):
            confirmed = enabled or st.checkbox(
                tr(
                    "I reviewed the hosting and retention details and approve analytics for consenting visitors.",
                    "راجعت الاستضافة ومدة الاحتفاظ وأعتمد تسجيل الزيارات لمن يوافق على الإحصاءات.",
                )
            )
            if st.form_submit_button(
                tr("Pause recording", "إيقاف التسجيل") if enabled else tr("Enable recording", "تفعيل التسجيل")
            ):
                if confirmed:
                    store.set_analytics(policy, not enabled)
                    st.rerun()
                else:
                    st.error(tr("Review and confirm before enabling.", "راجِع الإعدادات وأكّد الموافقة قبل التفعيل."))

    today = datetime.now(RIYADH).date()
    options = [tr("Last 7 days", "آخر 7 أيام"), tr("Last 30 days", "آخر 30 يومًا"), tr("Custom dates", "فترة مخصّصة")]
    period = st.radio(tr("Period", "الفترة"), options, horizontal=True, key="visit_period")
    if period == options[2]:
        left, right = st.columns(2)
        start = left.date_input(
            tr("From", "من تاريخ"), today - timedelta(days=6), max_value=today, format="DD/MM/YYYY", key="visit_start"
        )
        end = right.date_input(
            tr("Through", "إلى تاريخ"), today, max_value=today, format="DD/MM/YYYY", key="visit_end"
        )
        if not start or not end or end < start:
            st.error(
                tr("Choose an end date on or after the start date.", "اختَر تاريخ نهاية يساوي تاريخ البداية أو يليه.")
            )
            return
    else:
        start = today - timedelta(days=6 if period == options[0] else 29)
        end = today
    data = store.visit_report(start, end)
    days = (end - start).days + 1
    span = f"{start:%d/%m/%Y} – {end:%d/%m/%Y}"
    st.caption(
        tr(
            f"{span} · Both dates included, Riyadh time",
            f"من {start:%d/%m/%Y} إلى {end:%d/%m/%Y} شاملًا اليومين بتوقيت الرياض",
        )
    )
    summary(
        [
            (tr("Visits in period", "زيارات الفترة"), data["visits"]),
            (tr("Distinct browsers", "متصفحات مختلفة"), data["visitors"]),
            (tr("Visits today", "زيارات اليوم"), data["today"]),
        ]
    )
    st.caption(
        tr(
            "Two new tabs in one browser usually count as two visits and one browser. Reloading the same tab does not add a visit. Admin pages are excluded.",
            "فتح الموقع في تبويبين جديدين من المتصفح نفسه يُحسب عادةً زيارتين ومتصفحًا واحدًا. تحديث التبويب نفسه لا يزيد العدد. صفحات الإدارة مستثناة.",
        )
    )
    if not data["visits"]:
        empty(
            tr("No visits recorded for this period", "لا توجد زيارات مسجّلة في هذه الفترة"),
            tr("Only retained data is shown.", "تظهر البيانات المحفوظة فقط. لا تُسترجع زيارات ما قبل التفعيل."),
        )
        return

    # At most 30 buckets for wide ranges, with the complete daily breakdown below.
    width = ceil(days / 30)
    dates = [start + timedelta(days=i) for i in range(days)]
    values = [data["daily"].get(day.isoformat(), 0) for day in dates]
    totals = [sum(values[i : i + width]) for i in range(0, days, width)]
    section(
        tr("Daily visits", "الزيارات اليومية") if width == 1 else tr("Visits by period", "الزيارات حسب الفترة"),
        "" if width == 1 else tr(f"Each bar covers up to {width} days.", f"كل عمود يمثل فترة تصل إلى {width} يومًا."),
    )
    ticks = {round(i * (len(totals) - 1) / 4) for i in range(5)}
    bars = []
    for i, n in enumerate(totals):
        first = dates[i * width]
        last = dates[min((i + 1) * width, days) - 1]
        tick = first.strftime("%d/%m" if days <= 366 else "%m/%y") if len(totals) <= 7 or i in ticks else ""
        title = first.isoformat() if first == last else f"{first} – {last}"
        bars.append(
            f'<div title="{title} · {n}"><span style="height:{100 * n / max(totals):.3f}%">'
            f"<b>{n if len(totals) <= 7 else ''}</b></span><small>{tick}</small></div>"
        )
    st.markdown(
        f'<div class="bars days-{7 if len(totals) <= 7 else 30}" dir="ltr" aria-hidden="true">{"".join(bars)}</div>',
        unsafe_allow_html=True,
    )
    with st.expander(tr("Daily totals", "الأعداد حسب التاريخ")):
        records(
            tr("Visits", "الزيارات"),
            [tr("Date", "التاريخ"), tr("Visits", "الزيارات")],
            [(day.isoformat(), str(n)) for day, n in reversed(list(zip(dates, values)))],
        )


def security_tables(store, tr):
    events = {
        "admin_access": tr("Dashboard opened", "فتح لوحة الإدارة"),
        "admin_login": tr("Sign in", "تسجيل الدخول"),
        "admin_logout": tr("Sign out", "تسجيل الخروج"),
        "auth_failure": tr("Failed sign-in", "محاولة دخول فاشلة"),
        "password_changed": tr("Password changed", "تغيير كلمة المرور"),
        "request_view": tr("Consultations viewed", "عرض الاستشارات"),
        "attachment_download": tr("Attachment downloaded", "تنزيل مرفق"),
        "data_deleted": tr("Data deleted", "حذف بيانات"),
        "retention_run": tr("Retention review", "مراجعة مدة الاحتفاظ"),
        "invalid_event": tr("Rejected event", "حدث مرفوض"),
    }

    def event_name(code):
        label = events.get(code.removesuffix("_spike"), code)
        return tr("Unusual activity · ", "نشاط مرتفع · ") + label if code.endswith("_spike") else label

    headings = [tr("Activity", "النشاط"), tr("Riyadh time", "توقيت الرياض")]
    for title, items, counts in [
        (tr("Pending alerts", "التنبيهات المعلّقة"), store.pending_alerts(), False),
        (tr("Recent events", "الأحداث الأخيرة"), store.security_summary(), True),
    ]:
        section(title)
        if items:
            records(
                title,
                headings + ([tr("Count", "العدد")] if counts else []),
                [
                    [event_name(r["category"]), local_time(r["created_at"])] + ([r["count"]] if counts else [])
                    for r in items
                ],
            )
        else:
            empty(tr("No entries", "لا توجد سجلات"))


def navigate(page):
    st.session_state.admin_page = page
    st.session_state.pop("office_delete", None)


def dashboard(store, password, default_phone, get_secret, language, tr, logo_data, policy, alert_delivery_ready):
    pages = {
        "inbox": (
            tr("Consultations", "الاستشارات"),
            "inbox",
            tr("Follow up on requests and update their status.", "تابع طلبات الاستشارة وحدّث حالتها."),
        ),
        "privacy": (
            tr("Privacy requests", "طلبات الخصوصية"),
            "policy",
            tr("Track identities, responses and deadlines.", "تابع طلبات أصحاب البيانات ومواعيد الرد."),
        ),
        "visits": (
            tr("Visitor insights", "إحصاءات الزيارة"),
            "bar_chart",
            tr("Explore website traffic by day.", "راجع حركة الزوار حسب اليوم."),
        ),
        "settings": (
            tr("Office settings", "إعدادات المكتب"),
            "tune",
            tr("Manage the information shown on your website.", "عدّل بيانات التواصل ومعلومات المكتب على الموقع."),
        ),
        "security": (
            tr("Security", "الأمان"),
            "shield",
            tr("Monitor access, alerts and account security.", "راجع نشاط الدخول والتنبيهات وأمان الحساب."),
        ),
    }
    active = st.session_state.get("admin_page", "inbox")
    css = Path(__file__).with_name("admin_dashboard.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    with st.container(key="dashboard"):
        side, body = st.columns([1, 4], gap="large")
    with side:
        st.markdown(
            f'<a class="firm" href="/" target="_self"><img src="data:image/svg+xml;base64,{logo_data}" alt="محمد منصور السبعان | Mohammed Mansour Alsabaan"></a>',
            unsafe_allow_html=True,
        )
        with st.container(key="navigation"):
            short = {
                "inbox": tr("Inbox", "الطلبات"),
                "privacy": tr("Privacy", "الخصوصية"),
                "visits": tr("Visits", "الزيارات"),
                "settings": tr("Office", "المكتب"),
                "security": tr("Security", "الأمان"),
            }
            for key, (_, icon, _) in pages.items():
                st.button(
                    short[key],
                    key="go_" + key,
                    icon=f":material/{icon}:",
                    type="primary" if active == key else "secondary",
                    use_container_width=True,
                    on_click=navigate,
                    args=(key,),
                )
        with st.container(key="utilities"):
            st.link_button(tr("Website", "الموقع"), "/", icon=":material/open_in_new:", use_container_width=True)
            if st.button(
                "English" if language == "ar" else "العربية",
                key="admin_language_toggle",
                icon=":material/language:",
                use_container_width=True,
            ):
                st.query_params["admin_lang"] = "en" if language == "ar" else "ar"
                st.rerun()
            if st.button(
                tr("Sign out", "تسجيل الخروج"),
                key="admin_signout",
                icon=":material/logout:",
                use_container_width=True,
            ):
                store.security_event("admin_logout")
                for key in list(st.session_state):
                    if key.startswith(("admin_", "office_", "security_")):
                        del st.session_state[key]
                st.rerun()
        st.markdown(
            '<div class="session-note">'
            + tr("Locks after 30 minutes of inactivity.", "تُقفل الجلسة بعد 30 دقيقة من عدم النشاط.")
            + "</div>",
            unsafe_allow_html=True,
        )
    with body:
        title, _, subtitle = pages[active]
        page_header(title, subtitle, tr)
        if active == "inbox":
            show_consultations(store, password, get_secret, language, tr, policy)
        elif active == "privacy":
            show_dsr(store, tr)
        elif active == "visits":
            show_visits(store, policy, tr)
        elif active == "settings":
            show_settings(store, default_phone, tr)
        else:
            show_security(store, password, get_secret, tr, policy, alert_delivery_ready)


def show_consultations(store, password, get_secret, language, tr, policy):
    from client_encryption import recipient
    from security_monitor import deliver_alerts

    metrics = store.metrics()
    summary(
        [
            (tr("Total requests", "إجمالي الطلبات"), metrics["total"]),
            (tr("Open", "مفتوحة"), metrics["open"]),
            (tr("Closed", "مغلقة"), metrics["closed"]),
        ],
        (tr("Closure rate", "نسبة الإغلاق"), metrics["closed"], metrics["total"]),
    )
    if not policy.approved:
        st.warning(
            tr("Collection is paused pending privacy approval.", "استقبال الطلبات متوقف حتى اعتماد إعدادات الخصوصية.")
        )
    else:
        try:
            recipient(get_secret("CONSULTATION_PUBLIC_KEY").strip())
        except (ValueError, TypeError):
            st.warning(
                tr(
                    "Set the office public key to accept encrypted forms.",
                    "أضف المفتاح العام للمكتب لتفعيل استقبال النماذج المشفّرة.",
                )
            )
    count = store.encrypted_count()
    if count:
        show_encrypted(store, count, language, password, tr)
    if metrics["total"] == count:
        if not count:
            empty(
                tr("No consultations yet", "لا توجد استشارات بعد"),
                tr("New requests will appear here.", "ستظهر الطلبات الجديدة هنا."),
            )
        return
    section(
        tr("Earlier requests and WhatsApp", "الطلبات السابقة وواتساب") if count else tr("Request log", "سجل الطلبات"),
        tr(
            "WhatsApp records a handoff only. Up to 50 results are shown.",
            "يُسجّل واتساب الانتقال للمحادثة فقط. تُعرض حتى 50 نتيجة.",
        ),
    )
    filter_col, search_col = st.columns([1, 3])
    status = filter_col.selectbox(
        tr("Status", "الحالة"),
        ["All", "Open", "Closed"],
        format_func=lambda v: tr(v, {"All": "الكل", "Open": "مفتوحة", "Closed": "مغلقة"}[v]),
    )
    query = (
        search_col.text_input(
            tr("Search requests", "البحث في الطلبات"),
            placeholder=tr("Name, mobile, service or subject", "الاسم أو الجوال أو الخدمة أو الموضوع"),
            max_chars=100,
        )
        .strip()
        .lower()
    )
    shown = store.requests(limit=50, query=query, status=status)
    result_signature = tuple(row["id"] for row in shown)
    if shown and st.session_state.get("security_last_result_signature") != result_signature:
        store.security_event("request_view", count=len(shown))
        st.session_state.security_last_result_signature = result_signature
    if not shown:
        st.info(tr("No matching requests yet", "لا توجد طلبات مطابقة"))
    else:
        records(
            tr("Requests", "الطلبات"),
            [
                tr("Client", "العميل"),
                tr("Service", "الخدمة"),
                tr("Mobile", "الجوال"),
                tr("Received in Riyadh", "الاستلام بتوقيت الرياض"),
                tr("Status", "الحالة"),
            ],
            [
                (
                    r["name"] or tr("WhatsApp handoff", "إحالة واتساب"),
                    r["service"],
                    r["mobile"],
                    local_time(r["created_at"]),
                    (r["status"], tr(r["status"].title(), "مفتوح" if r["status"] == "open" else "مغلق")),
                )
                for r in shown
            ],
        )
        section(tr("Request details", "تفاصيل الطلب"))
        lookup = {r["id"]: r for r in shown}
        selected = st.selectbox(
            tr("Open a request", "عرض الطلب"),
            list(lookup),
            format_func=lambda ident: (
                f"{lookup[ident]['name'] or tr('WhatsApp enquiry', 'استفسار واتساب')} · {lookup[ident]['service'] or tr('General consultation', 'استشارة عامة')} · {ident[:8]}"
            ),
        )
        row = lookup[selected]
        if st.session_state.get("security_last_request") != selected:
            store.security_event("request_view")
            st.session_state.security_last_request = selected
        detail = [
            (tr("Client", "العميل"), row["name"]),
            (tr("Service", "الخدمة"), row["service"]),
            (tr("Mobile", "الجوال"), row["mobile"]),
            (tr("Email", "البريد الإلكتروني"), row["email"]),
            (tr("Language", "اللغة"), "العربية" if row["language"] == "ar" else "English"),
            (tr("Source", "المصدر"), "WhatsApp" if row["source"] == "whatsapp" else tr("Form", "النموذج")),
            (tr("Subject", "الموضوع"), row["subject"]),
            (tr("Description", "التفاصيل"), row["details"]),
            (tr("Request ID", "رقم الطلب"), selected),
        ]
        pairs = "".join(
            f"<div><dt>{label}</dt><dd><bdi>{escape(value or '—')}</bdi></dd></div>" for label, value in detail
        )
        st.markdown(f'<dl class="request-info">{pairs}</dl>', unsafe_allow_html=True)
        for item in store.attachments(selected):
            if st.download_button(
                f"{tr('Download', 'تنزيل')}: {item['filename']}",
                item["content"],
                file_name=item["filename"],
                mime="application/octet-stream",
                key="attachment_" + item["id"],
            ):
                store.security_event("attachment_download")
                deliver_alerts(store, get_secret)
        with st.form("edit_" + selected):
            new_status = st.radio(
                tr("Request status", "حالة الطلب"),
                ["open", "closed"],
                index=0 if row["status"] == "open" else 1,
                horizontal=True,
                format_func=lambda v: tr(v.title(), "مفتوح" if v == "open" else "مغلق"),
            )
            notes = st.text_area(
                tr("Internal notes (admin only)", "ملاحظات داخلية للإدارة فقط"), value=row["notes"], max_chars=5000
            )
            if st.form_submit_button(tr("Save request", "حفظ الطلب")):
                store.update_request(selected, new_status, notes)
                st.rerun()
        delete_controls(store, selected, password, tr)


def show_settings(store, default_phone, tr):
    section(tr("Public contact information", "التواصل ومعلومات المكتب"))
    settings = store.settings(default_phone)
    if st.session_state.pop("office_saved", False):
        st.success(tr("Office settings saved", "تم حفظ إعدادات المكتب"))
    if not settings.get("privacy_email") or not settings.get("license_number"):
        st.warning(
            tr(
                "Add the privacy email, licence number and full address. The privacy policy shows “to be added” until you do.",
                "أضف بريد الخصوصية ورقم الترخيص والعنوان الكامل؛ تظهر سياسة الخصوصية «يُضاف قريبًا» حتى تضيفها.",
            )
        )
    st.caption(
        tr("Saved changes appear when the website reloads.", "تظهر التغييرات المحفوظة عند إعادة تحميل الموقع.")
    )
    with st.form("office_settings"):
        phone = st.text_input(
            tr("Website WhatsApp and phone number", "رقم واتساب والاتصال على الموقع"),
            value=settings["whatsapp"],
            max_chars=25,
            placeholder="9665XXXXXXXX",
        )
        st.caption(
            tr(
                "Include the country code, or enter a Saudi mobile starting with 05.",
                "أدخل الرقم مع رمز الدولة، أو رقم جوال سعودي يبدأ بـ 05.",
            )
        )
        ar, en = st.columns(2)
        address_ar = ar.text_input(
            tr("Address in Arabic", "العنوان بالعربية"), value=settings["address_ar"], max_chars=300
        )
        address_en = en.text_input(
            tr("Address in English", "العنوان بالإنجليزية"), value=settings["address_en"], max_chars=300
        )
        hours_ar = ar.text_input(
            tr("Working hours in Arabic", "ساعات العمل بالعربية"), value=settings["hours_ar"], max_chars=300
        )
        hours_en = en.text_input(
            tr("Working hours in English", "ساعات العمل بالإنجليزية"), value=settings["hours_en"], max_chars=300
        )
        lat = ar.number_input(
            tr("Latitude", "خط العرض"),
            min_value=-90.0,
            max_value=90.0,
            value=float(settings["latitude"]),
            format="%.7f",
        )
        lng = en.number_input(
            tr("Longitude", "خط الطول"),
            min_value=-180.0,
            max_value=180.0,
            value=float(settings["longitude"]),
            format="%.7f",
        )
        maps = st.text_input(
            tr("Google Maps directions link", "رابط الاتجاهات في خرائط Google"),
            value=settings["maps_url"],
            max_chars=1000,
        )
        privacy_email = ar.text_input(
            tr("Privacy email (shown in the privacy policy)", "بريد الخصوصية (يظهر في سياسة الخصوصية)"),
            value=settings.get("privacy_email", ""),
            max_chars=254,
        )
        license_number = en.text_input(
            tr("Licence / commercial registration number", "رقم الترخيص / السجل التجاري"),
            value=settings.get("license_number", ""),
            max_chars=100,
        )
        if st.form_submit_button(tr("Save office settings", "حفظ إعدادات المكتب")):
            try:
                store.save_settings(
                    dict(
                        whatsapp=phone,
                        address_ar=address_ar,
                        address_en=address_en,
                        hours_ar=hours_ar,
                        hours_en=hours_en,
                        latitude=lat,
                        longitude=lng,
                        maps_url=maps,
                        privacy_email=privacy_email.strip(),
                        license_number=license_number.strip(),
                    )
                )
                st.session_state.office_saved = True
                st.rerun()
            except (ValueError, TypeError):
                st.error(
                    tr(
                        "Check the phone number, privacy email, coordinates, text fields and HTTPS Google Maps link.",
                        "تحقق من رقم التواصل وبريد الخصوصية والإحداثيات والنصوص ورابط خرائط Google الآمن.",
                    )
                )


def show_security(store, password, get_secret, tr, policy, alert_delivery_ready):
    from security_monitor import deliver_alerts

    section(tr("Security monitoring", "مراقبة الأمان"))
    if not alert_delivery_ready:
        st.warning(
            tr(
                "Email alerts are unavailable. Check the recipient and SMTP settings.",
                "تعذّر إرسال تنبيهات البريد. راجع عنوان المستلم وإعدادات البريد الصادر.",
            )
        )
    if not policy.approved:
        st.warning(
            tr(
                "Consultation intake is paused. Manage visit recording in Visits.",
                "استقبال الاستشارات متوقف. يمكنك إدارة تسجيل الزيارات من قسم الزيارات.",
            )
        )
    security_tables(store, tr)
    section(tr("Change admin password", "تغيير كلمة مرور الإدارة"))
    st.caption(
        tr(
            "Use at least 12 characters. Changing the password signs out all sessions.",
            "استخدم 12 حرفًا على الأقل. يؤدي تغيير كلمة المرور إلى تسجيل الخروج من جميع الجلسات.",
        )
    )
    with st.form("change_admin_password", clear_on_submit=True):
        current = st.text_input(
            tr("Current password", "كلمة المرور الحالية"), type="password", key="admin_current_password"
        )
        replacement = st.text_input(
            tr("New password", "كلمة المرور الجديدة"), type="password", key="admin_new_password", max_chars=1024
        )
        confirmation = st.text_input(
            tr("Confirm new password", "تأكيد كلمة المرور الجديدة"),
            type="password",
            key="admin_confirm_password",
            max_chars=1024,
        )
        change = st.form_submit_button(tr("Change password", "تغيير كلمة المرور"))
    if change:
        if not store.login_allowed():
            st.error(
                tr(
                    "Too many unsuccessful attempts. Please wait 15 minutes.",
                    "محاولات غير ناجحة كثيرة. انتظر 15 دقيقة.",
                )
            )
        elif replacement != confirmation:
            st.error(tr("New passwords do not match.", "كلمتا المرور الجديدتان غير متطابقتين."))
        elif not 12 <= len(replacement) <= 1024:
            st.error(tr("Use at least 12 characters.", "استخدم 12 حرفًا على الأقل."))
        elif not store.verify_admin_password(current, password):
            store.login_failed()
            st.error(tr("Incorrect current password.", "كلمة المرور الحالية غير صحيحة."))
        else:
            store.change_admin_password(current, replacement, password)
            store.security_event("password_changed")
            deliver_alerts(store, get_secret)
            store.login_succeeded()
            st.session_state.pop("admin_authenticated", None)
            st.session_state["admin_password_changed"] = True
            st.rerun()

    with st.expander(tr("Storage information", "معلومات التخزين")):
        st.caption(
            tr(
                "If storage resets, ADMIN_PASSWORD in Streamlit Secrets applies again.",
                "عند تصفير التخزين تعود كلمة المرور المحددة في إعدادات الخادم للعمل.",
            )
        )
        st.write(
            tr(
                "Stored here: consultation requests, uploaded attachments, internal notes, anonymous visit counts, office settings and the hashed password verifier.",
                "المحفوظ هنا: طلبات الاستشارة والمرفقات والملاحظات الداخلية وإحصاءات الزيارة المجهولة وإعدادات المكتب وبصمة كلمة المرور المشفّرة.",
            )
        )
        st.warning(
            tr(
                "Demo storage may reset after a restart or redeployment. Use test data only.",
                "قد تُحذف البيانات التجريبية عند إعادة التشغيل أو النشر. استخدم بيانات اختبار فقط.",
            )
        )


def show_dsr(store, tr):
    """Log of privacy requests from individuals: 30-day deadline, identity check, every request recorded."""
    types = {
        "access": tr("Access to data", "الاطلاع على البيانات"),
        "copy": tr("Copy of data", "نسخة من البيانات"),
        "correction": tr("Correction", "تصحيح"),
        "deletion": tr("Deletion", "حذف"),
        "withdrawal": tr("Withdraw consent", "سحب الموافقة"),
    }
    channels = {
        "email": tr("Email", "بريد إلكتروني"),
        "phone": tr("Phone", "هاتف"),
        "in_person": tr("In person", "حضوريًا"),
        "letter": tr("Letter", "خطاب"),
        "whatsapp": "WhatsApp",
    }
    statuses = {
        "open": tr("Open", "مفتوح"),
        "completed": tr("Completed", "مكتمل"),
        "refused": tr("Refused (with reason)", "مرفوض (مع السبب)"),
    }
    if st.session_state.pop("dsr_saved", False):
        st.success(tr("Request logged.", "تم تسجيل الطلب."))
    rows = store.dsr_requests()
    now = datetime.now(timezone.utc)

    def days_left(r):
        remaining = datetime.fromisoformat(r["due_at"]) - now
        return ceil(remaining.total_seconds() / 86400) if remaining.total_seconds() >= 0 else remaining.days

    opened = [r for r in rows if r["status"] == "open"]
    overdue = [r for r in opened if days_left(r) < 0]
    summary(
        [
            (tr("Open", "مفتوحة"), len(opened)),
            (tr("Overdue", "متأخرة"), len(overdue)),
            (tr("Completed", "مكتملة"), sum(r["status"] == "completed" for r in rows)),
        ]
    )
    st.caption(
        tr(
            "Up to 100 requests, open first. Verify identity before sharing or deleting data.",
            "الإحصاءات لأول 100 طلب مع عرض المفتوحة أولًا. تحقّق من الهوية قبل مشاركة البيانات أو حذفها.",
        )
    )
    st.caption(
        tr(
            "Log a request to access, copy, correct or erase personal data, or withdraw consent. Logging alone does not carry it out.",
            "سجّل هنا طلب شخص للاطلاع على بياناته أو نسخها أو تصحيحها أو حذفها أو سحب موافقته. التسجيل للمتابعة فقط ولا ينفّذ الطلب تلقائيًا.",
        )
    )
    with st.expander(tr("Log a privacy request", "تسجيل طلب خصوصية جديد"), expanded=not rows):
        st.caption(
            tr(
                "Record all channels. Respond within 30 days. To extend once, communicate the reason before the first deadline.",
                "سجّل الطلبات الواردة عبر جميع القنوات. مهلة الرد 30 يومًا، ويمكن تمديدها مرة واحدة 30 يومًا بعد إبلاغ مقدم الطلب بالسبب قبل انتهاء المهلة.",
            )
        )
        with st.form("dsr_new", clear_on_submit=True):
            a, b = st.columns(2)
            kind = a.selectbox(tr("Request type", "نوع الطلب"), list(types), format_func=types.get)
            channel = b.selectbox(tr("Received via", "وسيلة الاستلام"), list(channels), format_func=channels.get)
            ref = st.text_input(
                tr(
                    "Requester reference (name or consultation ID only)",
                    "مرجع مقدم الطلب (الاسم أو رقم الاستشارة فقط)",
                ),
                max_chars=120,
            )
            notes = st.text_area(
                tr("Notes (no ID numbers or case details)", "ملاحظات (دون أرقام هوية أو تفاصيل القضية)"),
                max_chars=2000,
            )
            if st.form_submit_button(tr("Log request", "تسجيل الطلب")):
                try:
                    store.add_dsr(kind, channel, ref, notes)
                    st.session_state.dsr_saved = True
                    st.rerun()
                except ValueError:
                    st.error(tr("Enter the requester reference.", "أدخل مرجع مقدم الطلب."))
    if not rows:
        empty(tr("No privacy requests yet", "لا توجد طلبات خصوصية بعد"))
        return
    section(tr("Privacy request log", "سجل طلبات الخصوصية"))
    records(
        tr("Privacy requests", "طلبات الخصوصية"),
        [
            tr("Requester", "مقدم الطلب"),
            tr("Type", "النوع"),
            tr("Received", "الاستلام"),
            tr("Deadline", "المهلة"),
            tr("Days left", "الأيام المتبقية"),
            tr("Verified", "التحقق"),
            tr("Status", "الحالة"),
        ],
        [
            (
                r["requester_ref"],
                types[r["request_type"]],
                local_time(r["received_at"], True),
                local_time(r["due_at"], True) + (tr(" · extended", " · ممدّدة") if r["extended"] else ""),
                ("late" if days_left(r) < 0 else "plain", str(days_left(r))) if r["status"] == "open" else "—",
                tr("Yes", "نعم") if r["identity_verified"] else tr("No", "لا"),
                (r["status"], statuses[r["status"]]),
            )
            for r in rows
        ],
    )
    section(tr("Follow-up", "متابعة الطلب"))
    lookup = {r["id"]: r for r in rows}
    selected = st.selectbox(
        tr("Update a request", "تحديث طلب"),
        list(lookup),
        format_func=lambda i: f"{types[lookup[i]['request_type']]} · {lookup[i]['requester_ref']} · {i[:8]}",
    )
    row = lookup[selected]
    st.caption(
        channels[row["channel"]] + " · " + tr("Due", "تاريخ الاستحقاق") + " " + local_time(row["due_at"], True)
    )
    if row["extended"]:
        st.text(tr("Extension reason", "سبب التمديد") + " · " + row["extension_reason"])
    with st.form("dsr_edit_" + selected):
        verified = st.checkbox(tr("Identity verified", "تم التحقق من الهوية"), value=bool(row["identity_verified"]))
        status = st.radio(
            tr("Status", "الحالة"),
            list(statuses),
            index=list(statuses).index(row["status"]),
            format_func=statuses.get,
            horizontal=True,
        )
        extend = (
            ""
            if row["extended"]
            else st.text_input(
                tr("Extend by 30 days: reason sent to the requester", "تمديد 30 يومًا: السبب المُبلَّغ لمقدم الطلب"),
                max_chars=500,
            )
        )
        notes = st.text_area(
            tr("Notes / outcome (required if refused)", "ملاحظات / النتيجة (إلزامية عند الرفض)"),
            value=row["notes"],
            max_chars=2000,
        )
        if st.form_submit_button(tr("Save", "حفظ")):
            try:
                store.update_dsr(selected, status, verified, notes, extend)
                st.rerun()
            except ValueError as error:
                st.error(
                    tr(
                        str(error),
                        {
                            "Verify the requester identity before completing the request.": "تحقق من هوية مقدم الطلب قبل إكمال الطلب.",
                            "Record the reason for refusal.": "سجّل سبب الرفض.",
                        }.get(str(error), "تعذر الحفظ."),
                    )
                )
    if row["request_type"] in ("deletion", "withdrawal"):
        st.caption(
            tr(
                "To delete, open the Consultations tab, find the request and use “Permanently delete”. Also delete any WhatsApp chats, emails or downloaded files.",
                "للحذف: افتح تبويب الاستشارات، وابحث عن الطلب، واستخدم «حذف هذا الطلب نهائيًا». واحذف أيضًا محادثات واتساب والرسائل والملفات المنزّلة.",
            )
        )


def delete_controls(store, selected, password, tr):
    with st.expander(tr("Permanently delete this request", "حذف هذا الطلب نهائيًا")):
        st.caption(
            tr(
                "Verify the requester’s identity before deleting. Removes the request, notes, attachments and linked consent. External copies require separate follow-up.",
                "تحقق من هوية مقدم الطلب قبل الحذف. يُحذف الطلب والملاحظات والمرفقات والموافقة المرتبطة به. النسخ الخارجية تتطلب متابعة منفصلة.",
            )
        )
        with st.form("delete_request_" + selected):
            delete_password = st.text_input(tr("Confirm admin password", "تأكيد كلمة مرور الإدارة"), type="password")
            delete_confirmation = st.checkbox(
                tr("Identity verified; permanently delete this request", "تم التحقق من الهوية؛ احذف هذا الطلب نهائيًا")
            )
            delete_submit = st.form_submit_button(tr("Delete permanently", "الحذف نهائيًا"))
        if delete_submit:
            if not store.login_allowed():
                st.error(tr("Too many attempts. Wait 15 minutes.", "محاولات كثيرة. انتظر 15 دقيقة."))
            elif not delete_confirmation:
                st.error(tr("Confirm deletion first.", "يرجى تأكيد الحذف."))
            elif not store.verify_admin_password(delete_password, password):
                store.login_failed()
                st.error(tr("Incorrect password.", "كلمة المرور غير صحيحة."))
            else:
                store.delete_request(selected)
                st.session_state.pop("security_last_request", None)
                st.rerun()


def show_encrypted(store, count, language, password, tr):
    import streamlit.components.v1 as components

    section(
        tr("Encrypted consultations", "الاستشارات المشفّرة"),
        tr(
            f"{count} {'request' if count == 1 else 'requests'} · Locks after 10 minutes of inactivity.",
            f"عدد الطلبات {count} · يُقفل العرض بعد 10 دقائق من عدم النشاط.",
        ),
    )
    page = 1
    if count > 50:
        page = st.number_input(
            tr("Page (50 requests each)", "الصفحة (٥٠ طلبًا لكل صفحة)"),
            min_value=1,
            max_value=(count + 49) // 50,
            step=1,
        )
    rows = store.encrypted_page((page - 1) * 50)
    ids = {row["id"] for row in rows}
    signature = tuple(row["id"] for row in rows)
    if signature != st.session_state.get("office_page"):
        store.security_event("request_view", count=len(rows))
        st.session_state.office_page = signature
    viewer = components.declare_component("office_reader", path=str(Path(__file__).parent / "website/secure"))
    event = viewer(
        rows=rows,
        language=language,
        receipt=st.session_state.get("office_receipt"),
        key="office_reader",
        default=None,
    )
    if (
        isinstance(event, dict)
        and event.get("id") in ids
        and event.get("token") != st.session_state.get("office_token")
    ):
        st.session_state.office_token = event["token"]
        ident = event["id"]
        if event.get("action") == "save":
            ok = False
            try:
                store.save_encrypted(ident, event.get("status"), event.get("notes"), event.get("revision"))
                ok = True
            except ValueError:
                store.security_event("invalid_event")
            st.session_state.office_receipt = dict(id=ident, ok=ok, token=event["token"])
            st.rerun()
        elif event.get("action") == "delete":
            st.session_state.office_delete = ident
    selected = st.session_state.get("office_delete")
    if selected in ids:
        st.warning(tr("Confirm the request ID before deletion", "تأكد من رقم الطلب قبل الحذف") + " · " + selected)
        if st.button(tr("Cancel deletion", "إلغاء الحذف")):
            st.session_state.pop("office_delete", None)
            st.rerun()
        delete_controls(store, selected, password, tr)
