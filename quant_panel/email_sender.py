"""Email sender module for sending reports via SMTP.
"""

import logging
import smtplib
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

logger = logging.getLogger(__name__)


class EmailSender:
    """Send emails via SMTP."""

    def __init__(
        self,
        smtp_host: str,
        smtp_port: int,
        username: str,
        password: str,
        use_tls: bool = True,
    ):
        """Initialize email sender.

        Args:
            smtp_host: SMTP server host
            smtp_port: SMTP server port
            username: SMTP username
            password: SMTP password
            use_tls: Whether to use TLS encryption
        """
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.use_tls = use_tls

        logger.info(f"Initialized EmailSender for {username} via {smtp_host}:{smtp_port}")

    def send_report(
        self,
        to_address: str,
        subject: str,
        html_content: str,
        images: Optional[dict] = None,
    ) -> bool:
        """Send HTML report email.

        Args:
            to_address: Recipient email address
            subject: Email subject
            html_content: HTML content
            images: Optional dict of {cid: base64_image_data}

        Returns:
            True if sent successfully
        """
        try:
            # Create message
            msg = MIMEMultipart('related')
            msg['Subject'] = subject
            msg['From'] = self.username
            msg['To'] = to_address

            # Attach HTML content
            html_part = MIMEText(html_content, 'html', 'utf-8')
            msg.attach(html_part)

            # Attach images if provided
            if images:
                for cid, img_data in images.items():
                    img = MIMEImage(img_data, 'png')
                    img.add_header('Content-ID', f'<{cid}>')
                    img.add_header('Content-Disposition', 'inline')
                    msg.attach(img)

            # Send via SMTP
            if self.smtp_port == 465:
                # SSL connection
                server = smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=10)
            else:
                # STARTTLS connection
                server = smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=10)
                if self.use_tls:
                    server.starttls()

            with server:
                server.login(self.username, self.password)
                server.send_message(msg)

            logger.info(f"Email sent successfully to {to_address}")
            return True

        except smtplib.SMTPAuthenticationError as e:
            logger.error(f"SMTP authentication failed: {e}")
            return False
        except smtplib.SMTPException as e:
            logger.error(f"SMTP error: {e}")
            return False
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False

    def test_connection(self) -> bool:
        """Test SMTP connection.

        Returns:
            True if connection successful
        """
        try:
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                if self.use_tls:
                    server.starttls()
                server.login(self.username, self.password)
                logger.info("SMTP connection test successful")
                return True
        except Exception as e:
            logger.error(f"SMTP connection test failed: {e}")
            return False
