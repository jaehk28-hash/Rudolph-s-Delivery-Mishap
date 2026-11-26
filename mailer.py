"""인증 코드 메일 발송 (표준 라이브러리 SMTP)."""
import smtplib
import ssl
from email.message import EmailMessage


def send_mail(conf, to, subject, body):
    """465 포트는 SSL, 그 외는 STARTTLS. 실패하면 예외를 던진다."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = conf["MAIL_FROM"] or conf["SMTP_USER"]
    msg["To"] = to
    msg.set_content(body)

    host, port = conf["SMTP_HOST"], conf["SMTP_PORT"]
    ctx = ssl.create_default_context()
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=10, context=ctx)
    else:
        server = smtplib.SMTP(host, port, timeout=10)
    with server as s:
        if port != 465:
            s.starttls(context=ctx)
        if conf["SMTP_USER"]:
            s.login(conf["SMTP_USER"], conf["SMTP_PASSWORD"])
        s.send_message(msg)
