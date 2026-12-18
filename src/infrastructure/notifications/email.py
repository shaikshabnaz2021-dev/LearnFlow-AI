# LearnFlow AI - Email Notification Provider
# Email delivery via SMTP with templating and retry logic

import asyncio
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

import aiosmtplib

from src.shared import get_logger, settings
from src.shared.exceptions import ProviderError, ProviderUnavailableError

logger = get_logger("email")


class EmailProvider:
    """Email delivery via SMTP with connection pooling and retries."""

    def __init__(self):
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.username = settings.SMTP_USER
        self.password = settings.SMTP_PASSWORD
        self.from_email = settings.EMAIL_FROM
        self.use_tls = True
        self.timeout = 30

    async def send_email(
        self,
        to: list[str],
        subject: str,
        html_content: str,
        text_content: str | None = None,
        from_email: str | None = None,
        reply_to: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Send email with HTML and optional text content."""
        if not self.host or not self.username:
            raise ProviderError("Email provider not configured")

        from_email = from_email or self.from_email

        # Create message
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = from_email
        msg["To"] = ", ".join(to)
        msg["Date"] = datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S GMT")

        if reply_to:
            msg["Reply-To"] = reply_to

        # Add custom headers
        if headers:
            for key, value in headers.items():
                msg[key] = value

        # Add text part
        if text_content:
            msg.attach(MIMEText(text_content, "plain", "utf-8"))

        # Add HTML part
        msg.attach(MIMEText(html_content, "html", "utf-8"))

        # Send with retries
        return await self._send_with_retry(msg, to, from_email)

    async def send_template_email(
        self,
        to: list[str],
        template_name: str,
        template_data: dict,
        subject: str,
        from_email: str | None = None,
    ) -> dict[str, Any]:
        """Send email using a template."""
        # Load template (would be from file/template engine in production)
        html_content = self._render_template(template_name, template_data)
        text_content = self._render_text_template(template_name, template_data)

        return await self.send_email(
            to=to,
            subject=subject,
            html_content=html_content,
            text_content=text_content,
            from_email=from_email,
        )

    async def send_bulk_emails(
        self,
        recipients: list[dict],  # Each: {to, subject, html_content, text_content}
        batch_size: int = 50,
        delay_between_batches: float = 1.0,
    ) -> list[dict[str, Any]]:
        """Send bulk emails with batching and rate limiting."""
        results = []

        for i in range(0, len(recipients), batch_size):
            batch = recipients[i : i + batch_size]

            tasks = []
            for recipient in batch:
                task = self.send_email(
                    to=[recipient["to"]],
                    subject=recipient["subject"],
                    html_content=recipient["html_content"],
                    text_content=recipient.get("text_content"),
                )
                tasks.append(task)

            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            for j, result in enumerate(batch_results):
                if isinstance(result, Exception):
                    logger.error("Bulk email failed", recipient=batch[j]["to"], error=str(result))
                    results.append({"to": batch[j]["to"], "status": "failed", "error": str(result)})
                else:
                    results.append(
                        {
                            "to": batch[j]["to"],
                            "status": "sent",
                            "message_id": result.get("message_id"),
                        }
                    )

            # Delay between batches to respect rate limits
            if i + batch_size < len(recipients):
                await asyncio.sleep(delay_between_batches)

        return results

    async def _send_with_retry(
        self,
        message: MIMEMultipart,
        to: list[str],
        from_email: str,
        max_retries: int = 3,
    ) -> dict[str, Any]:
        """Send email with exponential backoff retry."""
        last_error = None

        for attempt in range(max_retries):
            try:
                await self._send_smtp(message, to, from_email)
                logger.info("Email sent successfully", to=to, attempt=attempt + 1)
                return {"status": "sent", "attempts": attempt + 1}
            except Exception as e:
                last_error = e
                logger.warning("Email send failed", attempt=attempt + 1, error=str(e))
                if attempt < max_retries - 1:
                    await asyncio.sleep(2**attempt)  # Exponential backoff

        logger.error("Email send failed after retries", to=to, error=str(last_error))
        raise ProviderUnavailableError(
            f"Email delivery failed after {max_retries} attempts: {last_error}"
        )

    async def _send_smtp(
        self,
        message: MIMEMultipart,
        to: list[str],
        from_email: str,
    ) -> None:
        """Send email via SMTP."""
        try:
            await aiosmtplib.send(
                message,
                hostname=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                use_tls=self.use_tls,
                timeout=self.timeout,
            )
        except aiosmtplib.SMTPException as e:
            logger.error("SMTP error", error=str(e))
            raise ProviderUnavailableError(f"SMTP error: {e}")
        except Exception as e:
            logger.error("SMTP connection error", error=str(e))
            raise ProviderUnavailableError(f"SMTP connection failed: {e}")

    def _render_template(self, template_name: str, data: dict) -> str:
        """Render HTML email template (placeholder)."""
        # In production, use Jinja2 or similar template engine
        templates = {
            "welcome": f"""
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%); padding: 30px; border-radius: 12px 12px 0 0;">
                        <h1 style="color: white; margin: 0;">Welcome to LearnFlow AI!</h1>
                    </div>
                    <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 12px 12px;">
                        <p style="font-size: 18px;">Hi {data.get("name", "there")},</p>
                        <p>Welcome to LearnFlow AI - your personal AI learning and memory companion.</p>
                        <div style="text-align: center; margin: 30px 0;">
                            <a href="{data.get("action_url", "#")}" style="background: #2563eb; color: white; padding: 14px 28px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">
                                Import Your First Source →
                            </a>
                        </div>
                        <p style="color: #64748b;">Learn anything. Understand deeply. Remember longer. Apply confidently.</p>
                        <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 30px 0;">
                        <p style="color: #94a3b8; font-size: 12px; text-align: center;">
                            LearnFlow AI Team<br>
                            <a href="{data.get("unsubscribe_url", "#")}" style="color: #64748b;">Unsubscribe</a>
                        </p>
                    </div>
                </div>
            </body>
            </html>
            """,
            "billing_receipt": f"""
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background: #2563eb; padding: 20px; border-radius: 8px 8px 0 0;">
                        <h1 style="color: white; margin: 0;">Payment Receipt</h1>
                    </div>
                    <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 8px 8px;">
                        <p>Hi {data.get("name", "there")},</p>
                        <p>Thank you for your payment of <strong>₹{data.get("amount", "0")}</strong>.</p>
                        <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
                            <tr><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;"><strong>Plan:</strong></td><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;">{data.get("plan", "Pro")}</td></tr>
                            <tr><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;"><strong>Amount:</strong></td><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;">₹{data.get("amount", "0")}</td></tr>
                            <tr><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;"><strong>Period:</strong></td><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;">{data.get("period_start", "")} to {data.get("period_end", "")}</td></tr>
                            <tr><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;"><strong>Transaction ID:</strong></td><td style="padding: 10px;">{data.get("transaction_id", "")}</td></tr>
                        </table>
                        <p style="color: #64748b;">Your Pro subscription is now active. Enjoy unlimited learning!</p>
                    </div>
                </div>
            </body>
            </html>
            """,
        }
        return templates.get(
            template_name, f"<html><body><p>Template '{template_name}' not found</p></body></html>"
        )

    def _render_text_template(self, template_name: str, data: dict) -> str:
        """Render plain text email template."""
        templates = {
            "welcome": f"Welcome to LearnFlow AI!\n\nHi {data.get('name', 'there')},\n\nWelcome to LearnFlow AI - your personal AI learning and memory companion.\n\nGet started by importing your first source: {data.get('action_url', '#')}\n\nLearn anything. Understand deeply. Remember longer. Apply confidently.\n\n---\nLearnFlow AI Team\nUnsubscribe: {data.get('unsubscribe_url', '#')}",
            "billing_receipt": f"Payment Receipt\n\nThank you for your payment of ₹{data.get('amount', '0')}.\nPlan: {data.get('plan', 'Pro')}\nPeriod: {data.get('period_start', '')} to {data.get('period_end', '')}\nTransaction ID: {data.get('transaction_id', '')}\n\nLearnFlow AI Team",
        }
        return templates.get(template_name, f"Template '{template_name}' not found")


# Email Queue for async processing
class EmailQueue:
    """Queue for async email processing with priority support."""

    def __init__(self, redis_client):
        self.redis = redis_client
        self.provider = None

    async def enqueue(
        self,
        to: list[str],
        subject: str,
        html_content: str,
        text_content: str | None = None,
        priority: int = 0,  # Higher = more urgent
        delay_seconds: int = 0,
    ) -> str:
        """Add email to queue."""
        import json
        import uuid

        job_id = str(uuid.uuid4())
        job = {
            "id": str(uuid.uuid4()),
            "to": to,
            "subject": subject,
            "html_content": html_content,
            "text_content": text_content,
            "priority": priority,
            "created_at": datetime.utcnow().isoformat(),
            "delay_seconds": delay_seconds,
        }

        # Use sorted set for priority queue
        score = -priority * 1000000 + (datetime.utcnow().timestamp() + delay_seconds)
        await self.redis.zadd("email_queue", {json.dumps(job): score})

        return job_id

    async def process_queue(self, batch_size: int = 10) -> int:
        """Process queued emails."""
        if not self.provider:
            from src.infrastructure.notifications.email import EmailProvider

            self.provider = EmailProvider()

        # Get highest priority jobs that are ready
        now = datetime.utcnow().timestamp()
        jobs = await self.redis.zrangebyscore("email_queue", 0, now, start=0, num=batch_size)

        sent = 0
        for job_data in jobs:
            import json

            job = json.loads(job_data)
            try:
                await self.provider.send_email(
                    to=job["to"],
                    subject=job["subject"],
                    html_content=job["html_content"],
                    text_content=job.get("text_content"),
                )
                await self.redis.zrem("email_queue", json.dumps(job))
                sent += 1
            except Exception as e:
                logger.error("Failed to send queued email", job_id=job.get("id"), error=str(e))
                # Re-queue with lower priority
                job["priority"] = max(0, job.get("priority", 0) - 1)
                await self.enqueue(
                    to=job["to"],
                    subject=job["subject"],
                    html_content=job["html_content"],
                    text_content=job.get("text_content"),
                    priority=job.get("priority", 0),
                )
                await self.redis.zrem("email_queue", json.dumps(job))

        return sent


# Email Templates for LearnFlow
class EmailTemplates:
    """Pre-built email templates for LearnFlow."""

    @staticmethod
    def welcome(user_name: str, action_url: str, unsubscribe_url: str) -> tuple[str, str, str]:
        """Welcome email after signup."""
        subject = "Welcome to LearnFlow AI! 🎓"
        html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%); padding: 30px; border-radius: 12px 12px 0 0;">
                    <h1 style="color: white; margin: 0;">Welcome to LearnFlow AI! 🎓</h1>
                </div>
                <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 12px 12px;">
                    <p style="font-size: 18px;">Hi {user_name},</p>
                    <p>Welcome to LearnFlow AI - your personal AI learning and memory companion.</p>
                    <div style="text-align: center; margin: 30px 0;">
                        <a href="{action_url}" style="background: #2563eb; color: white; padding: 14px 28px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">
                            Import Your First Source →
                        </a>
                    </div>
                    <p style="color: #64748b;">Learn anything. Understand deeply. Remember longer. Apply confidently.</p>
                    <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 30px 0;">
                    <p style="color: #94a3b8; font-size: 12px; text-align: center;">
                        LearnFlow AI Team<br>
                        <a href="{unsubscribe_url}" style="color: #64748b;">Unsubscribe</a>
                    </p>
                </div>
            </body>
        </html>
        """
        text = f"""
Welcome to LearnFlow AI!

Hi {user_name},

Welcome to LearnFlow AI - your personal AI learning and memory companion.

Get started by importing your first source: {action_url}

Learn anything. Understand deeply. Remember longer. Apply confidently.

---
LearnFlow AI Team
Unsubscribe: {unsubscribe_url}
"""
        return "Welcome to LearnFlow AI! 🎓", text, ""

    @staticmethod
    def billing_receipt(
        user_name: str,
        plan: str,
        amount: int,
        period_start: str,
        period_end: str,
        transaction_id: str,
    ) -> tuple[str, str, str]:
        subject = f"Payment Receipt - {plan} Plan"
        html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: #2563eb; padding: 20px; border-radius: 8px 8px 0 0;">
                    <h1 style="color: white; margin: 0;">Payment Receipt</h1>
                </div>
                <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 8px 8px;">
                    <p>Hi {user_name},</p>
                    <p>Thank you for your payment of <strong>₹{amount}</strong>.</p>
                    <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
                        <tr><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;"><strong>Plan:</strong></td><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;">{plan}</td></tr>
                        <tr><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;"><strong>Amount:</strong></td><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;">₹{amount}</td></tr>
                        <tr><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;"><strong>Period:</strong></td><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;">{period_start} to {period_end}</td></tr>
                        <tr><td style="padding: 10px; border-bottom: 1px solid #e2e8f0;"><strong>Transaction ID:</strong></td><td style="padding: 10px;">{transaction_id}</td></tr>
                    </table>
                    <p style="color: #64748b;">Your Pro subscription is now active. Enjoy unlimited learning!</p>
                </div>
            </body>
        </html>
        """
        text = f"""Payment Receipt

Hi {user_name},

Thank you for your payment of ₹{amount}.

Plan: {plan}
Period: {period_start} to {period_end}
Transaction ID: {transaction_id}

Your Pro subscription is now active. Enjoy unlimited learning!

---
LearnFlow AI Team
"""
        return f"Payment Receipt - {plan} Plan", text, ""

    @staticmethod
    def payment_failed(user_name: str, retry_url: str) -> tuple[str, str, str]:
        subject = "Payment Failed - Action Required"
        html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: #dc2626; padding: 20px; border-radius: 8px 8px 0 0;">
                    <h1 style="color: white; margin: 0;">Payment Failed</h1>
                </div>
                <div style="background: #fef2f2; padding: 30px; border-radius: 0 0 8px 8px; border: 1px solid #fecaca;">
                    <p>Hi {user_name},</p>
                    <p>We couldn't process your payment for your Pro subscription.</p>
                    <div style="text-align: center; margin: 30px 0;">
                        <a href="{retry_url}" style="background: #dc2626; color: white; padding: 14px 28px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">
                            Update Payment Method
                        </a>
                    </div>
                    <p style="color: #64748b;">Your subscription will be paused if payment isn't updated within 7 days.</p>
                </div>
            </body>
        </html>
        """
        text = f"""Payment Failed

Hi {user_name},

We couldn't process your payment for your Pro subscription.

Please update your payment method: {retry_url}

Your subscription will be paused if payment isn't updated within 7 days.

---
LearnFlow AI Team
"""
        return "Payment Failed - Action Required", text, ""

    @staticmethod
    def subscription_cancelled(
        user_name: str, plan: str, access_until: str
    ) -> tuple[str, str, str]:
        subject = f"Your {plan} Subscription Cancelled"
        html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: #64748b; padding: 20px; border-radius: 8px 8px 0 0;">
                    <h1 style="color: white; margin: 0;">Subscription Cancelled</h1>
                </div>
                <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 8px 8px;">
                    <p>Hi {user_name},</p>
                    <p>Your {plan} subscription has been cancelled.</p>
                    <p>You'll continue to have access until <strong>{access_until}</strong>.</p>
                    <div style="text-align: center; margin: 30px 0;">
                        <a href="#" style="background: #2563eb; color: white; padding: 14px 28px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">
                            Reactivate Subscription
                        </a>
                    </div>
                </div>
            </body>
        </html>
        """
        text = f"""Subscription Cancelled

Hi {user_name},

Your {plan} subscription has been cancelled.

You'll continue to have access until {access_until}.

Reactivate: [link]

---
LearnFlow AI Team
"""
        return f"Your {plan} Subscription Cancelled", text, ""

    @staticmethod
    def weekly_digest(user_name: str, stats: dict, insights_url: str) -> tuple[str, str, str]:
        subject = "Your Weekly Learning Digest 📊"
        html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%); padding: 30px; border-radius: 12px 12px 0 0;">
                    <h1 style="color: white; margin: 0;">Your Weekly Digest 📊</h1>
                </div>
                <div style="background: #f8fafc; padding: 30px; border-radius: 0 0 12px 12px;">
                    <p style="font-size: 18px;">Hi {user_name},</p>
                    <p>Here's your learning summary for this week:</p>
                    <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; margin: 20px 0;">
                        <div style="background: white; padding: 20px; border-radius: 8px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                            <div style="font-size: 28px; font-weight: bold; color: #2563eb;">{stats.get("reviews", 0)}</div>
                            <div style="color: #64748b;">Reviews this week</div>
                        </div>
                        <div style="background: white; padding: 20px; border-radius: 8px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                            <div style="font-size: 28px; font-weight: bold; color: #059669;">{stats.get("study_minutes", 0)}</div>
                            <div style="color: #64748b;">Study time (min)</div>
                        </div>
                        <div style="background: white; padding: 20px; border-radius: 8px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                            <div style="font-size: 28px; font-weight: bold; color: #7c3aed;">{stats.get("concepts_mastered", 0)}</div>
                            <div style="color: #64748b;">Concepts mastered</div>
                        </div>
                        <div style="background: white; padding: 20px; border-radius: 8px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                            <div style="font-size: 28px; font-weight: bold; color: #dc2626;">{stats.get("streak", 0)}</div>
                            <div style="color: #64748b;">Day streak 🔥</div>
                        </div>
                    </div>
                    <div style="text-align: center; margin: 30px 0;">
                        <a href="{insights_url}" style="background: #2563eb; color: white; padding: 14px 28px; text-decoration: none; border-radius: 8px; font-weight: bold; display: inline-block;">
                            View Full Insights →
                        </a>
                    </div>
                </div>
            </body>
        </html>
        """
        text = f"""Your Weekly Learning Digest 📊

Hi {user_name},

Here's your learning summary for this week:

Reviews Completed: {stats.get("reviews", 0)}
Study Time: {stats.get("study_minutes", 0)} min
Concepts Mastered: {stats.get("concepts_mastered", 0)}
Day Streak: {stats.get("streak", 0)} 🔥

View Full Insights: {insights_url}

---
LearnFlow AI Team
"""
        return "Your Weekly Learning Digest 📊", text, ""


# Email Queue for async processing
class EmailQueue:
    """Queue for async email processing with priority support."""

    def __init__(self, redis_client):
        self.redis = redis_client
        self.provider = None

    async def enqueue(
        self,
        to: list[str],
        subject: str,
        html_content: str,
        text_content: str | None = None,
        priority: int = 0,  # Higher = more urgent
        delay_seconds: int = 0,
    ) -> str:
        """Add email to queue."""
        import json
        import uuid

        job_id = str(uuid.uuid4())
        job = {
            "id": str(uuid.uuid4()),
            "to": to,
            "subject": subject,
            "html_content": html_content,
            "text_content": text_content,
            "priority": priority,
            "created_at": datetime.utcnow().isoformat(),
            "delay_seconds": delay_seconds,
        }

        # Use sorted set for priority queue
        score = -priority * 1000000 + (datetime.utcnow().timestamp() + delay_seconds)
        await self.redis.zadd("email_queue", {json.dumps(job): score})

        return job_id

    async def process_queue(self, batch_size: int = 10) -> int:
        """Process queued emails."""
        if not self.provider:
            from src.infrastructure.notifications.email import EmailProvider

            self.provider = EmailProvider()

        # Get highest priority jobs that are ready
        now = datetime.utcnow().timestamp()
        jobs = await self.redis.zrangebyscore("email_queue", 0, now, start=0, num=batch_size)

        sent = 0
        for job_data in jobs:
            import json

            job = json.loads(job_data)
            try:
                await self.provider.send_email(
                    to=job["to"],
                    subject=job["subject"],
                    html_content=job["html_content"],
                    text_content=job.get("text_content"),
                )
                await self.redis.zrem("email_queue", json.dumps(job))
                sent += 1
            except Exception as e:
                logger.error("Failed to send queued email", job_id=job.get("id"), error=str(e))
                # Re-queue with lower priority
                job["priority"] = max(0, job.get("priority", 0) - 1)
                await self.enqueue(
                    to=job["to"],
                    subject=job["subject"],
                    html_content=job["html_content"],
                    text_content=job.get("text_content"),
                    priority=job.get("priority", 0),
                )
                await self.redis.zrem("email_queue", json.dumps(job))

        return sent
