"""Test email sending."""
import logging
from quant_panel.email_sender import EmailSender
from quant_panel.config import Config

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

config = Config.from_yaml('config.yaml')

print(f"Email config:")
print(f"  SMTP: {config.email.smtp_host}:{config.email.smtp_port}")
print(f"  Username: {config.email.username}")
print(f"  To: {config.email.to}")

sender = EmailSender(
    smtp_host=config.email.smtp_host,
    smtp_port=config.email.smtp_port,
    username=config.email.username,
    password=config.email.password,
)

# Test connection
print("\nTesting SMTP connection...")
conn_success = sender.test_connection()
print(f"Connection test: {'SUCCESS' if conn_success else 'FAILED'}")

# Test send
print("\nTesting send email...")
html = "<html><body><h1>Test Email</h1><p>This is a test.</p></body></html>"
send_success = sender.send_report(
    to_address=config.email.to,
    subject="[TEST] Email Test",
    html_content=html,
)
print(f"Send test: {'SUCCESS' if send_success else 'FAILED'}")
