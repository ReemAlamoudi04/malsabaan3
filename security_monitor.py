"""PII-free alerts. SMTP is optional and must be explicitly configured by the operator."""
import logging
import smtplib
import ssl
from email.message import EmailMessage


def deliver_alerts(store, get):
    recipient = get('SECURITY_ALERT_TO', '')
    host = get('SMTP_HOST', '')
    sender = get('SMTP_FROM', '')
    configured = bool(recipient and host and sender and get('SMTP_PASSWORD', ''))
    if not configured:
        return False
    # Queued messages contain event categories/counts only, never user-entered text.
    for alert in store.pending_alerts()[:3]:
        message = EmailMessage()
        message['From'], message['To'] = sender, recipient
        message['Subject'] = 'Al Sabaan security alert: ' + alert['category']
        message.set_content('Investigate the admin Security section. Alert ID: '+alert['id']+'\nCategory: '+alert['category']+'\nTime (UTC): '+alert['created_at'])
        try:
            with smtplib.SMTP_SSL(host, int(get('SMTP_PORT','465')), timeout=8, context=ssl.create_default_context()) as smtp:
                smtp.login(get('SMTP_USERNAME',sender),get('SMTP_PASSWORD',''))
                smtp.send_message(message)
            store.mark_alert_delivered(alert['id'])
        except Exception:
            # Deliberately omit exception messages: they can contain server credentials.
            logging.getLogger(__name__).error('Security alert delivery failed; alert remains pending')
            return False
    return True
