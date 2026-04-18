"""Tests for email sender module.

Uses mocking to avoid sending real emails during tests.
"""

from unittest.mock import MagicMock, patch

import pytest

from quant_panel.email_sender import EmailSender


class TestEmailSender:
    """Test suite for EmailSender class."""

    @pytest.fixture
    def sender(self):
        """Create an email sender."""
        return EmailSender(
            smtp_host="smtp.qq.com",
            smtp_port=465,
            username="test@qq.com",
            password="test_password",
            use_tls=True,
        )

    def test_init(self):
        """Test initialization."""
        sender = EmailSender(
            smtp_host="smtp.qq.com",
            smtp_port=465,
            username="test@qq.com",
            password="test_password",
        )

        assert sender.smtp_host == "smtp.qq.com"
        assert sender.smtp_port == 465
        assert sender.username == "test@qq.com"
        assert sender.password == "test_password"
        assert sender.use_tls is True

    @patch("quant_panel.email_sender.smtplib.SMTP")
    def test_send_report_success(self, mock_smtp_class, sender):
        """Test successful email sending."""
        mock_server = MagicMock()
        mock_smtp_class.return_value.__enter__ = MagicMock(return_value=mock_server)
        mock_smtp_class.return_value.__exit__ = MagicMock(return_value=False)

        result = sender.send_report(
            to_address="recipient@qq.com",
            subject="Test Report",
            html_content="<h1>Test</h1>",
        )

        assert result is True
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once_with("test@qq.com", "test_password")
        mock_server.send_message.assert_called_once()

    @patch("quant_panel.email_sender.smtplib.SMTP")
    def test_send_report_with_images(self, mock_smtp_class, sender):
        """Test sending email with embedded images."""
        mock_server = MagicMock()
        mock_smtp_class.return_value.__enter__ = MagicMock(return_value=mock_server)
        mock_smtp_class.return_value.__exit__ = MagicMock(return_value=False)

        images = {"chart1": "base64encodeddata", "chart2": "morebase64data"}

        result = sender.send_report(
            to_address="recipient@qq.com",
            subject="Test Report",
            html_content="<h1>Test</h1>",
            images=images,
        )

        assert result is True
        mock_server.send_message.assert_called_once()

    @patch("quant_panel.email_sender.smtplib.SMTP")
    def test_send_report_auth_failure(self, mock_smtp_class, sender):
        """Test authentication failure handling."""
        import smtplib

        mock_server = MagicMock()
        mock_server.login.side_effect = smtplib.SMTPAuthenticationError(
            535, b"Authentication failed"
        )
        mock_smtp_class.return_value.__enter__ = MagicMock(return_value=mock_server)
        mock_smtp_class.return_value.__exit__ = MagicMock(return_value=False)

        result = sender.send_report(
            to_address="recipient@qq.com",
            subject="Test Report",
            html_content="<h1>Test</h1>",
        )

        assert result is False

    @patch("quant_panel.email_sender.smtplib.SMTP")
    def test_send_report_smtp_error(self, mock_smtp_class, sender):
        """Test SMTP error handling."""
        import smtplib

        mock_server = MagicMock()
        mock_server.send_message.side_effect = smtplib.SMTPException("Send failed")
        mock_smtp_class.return_value.__enter__ = MagicMock(return_value=mock_server)
        mock_smtp_class.return_value.__exit__ = MagicMock(return_value=False)

        result = sender.send_report(
            to_address="recipient@qq.com",
            subject="Test Report",
            html_content="<h1>Test</h1>",
        )

        assert result is False

    @patch("quant_panel.email_sender.smtplib.SMTP")
    def test_test_connection_success(self, mock_smtp_class, sender):
        """Test successful connection test."""
        mock_server = MagicMock()
        mock_smtp_class.return_value.__enter__ = MagicMock(return_value=mock_server)
        mock_smtp_class.return_value.__exit__ = MagicMock(return_value=False)

        result = sender.test_connection()

        assert result is True
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once()

    @patch("quant_panel.email_sender.smtplib.SMTP")
    def test_test_connection_failure(self, mock_smtp_class, sender):
        """Test failed connection test."""
        mock_smtp_class.side_effect = Exception("Connection refused")

        result = sender.test_connection()

        assert result is False

    @patch("quant_panel.email_sender.smtplib.SMTP")
    def test_send_report_no_tls(self, mock_smtp_class):
        """Test sending without TLS."""
        sender = EmailSender(
            smtp_host="smtp.example.com",
            smtp_port=25,
            username="test@example.com",
            password="test_password",
            use_tls=False,
        )

        mock_server = MagicMock()
        mock_smtp_class.return_value.__enter__ = MagicMock(return_value=mock_server)
        mock_smtp_class.return_value.__exit__ = MagicMock(return_value=False)

        result = sender.send_report(
            to_address="recipient@example.com",
            subject="Test Report",
            html_content="<h1>Test</h1>",
        )

        assert result is True
        mock_server.starttls.assert_not_called()
