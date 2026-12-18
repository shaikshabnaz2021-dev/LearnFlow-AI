# LearnFlow AI - SQS Client
# Job queue operations with SQS

import json
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from typing import Any, Dict, List, Optional

from src.shared import settings, get_logger
from src.shared.exceptions import InternalError

logger = get_logger("sqs")


class SQSClient:
    """SQS client for job queue operations."""

    def __init__(self):
        self.client = boto3.client(
            "sqs",
            region_name=settings.SQS_REGION,
            config=Config(
                retries={"max_attempts": 3, "mode": "adaptive"},
            ),
        )
        self.ingest_queue_url = settings.SQS_INGEST_QUEUE_URL
        self.ai_queue_url = settings.SQS_AI_QUEUE_URL

    def _get_queue_url(self, job_type: str) -> str:
        """Get queue URL based on job type."""
        ingest_types = ["ingest_extract", "ingest_chunk", "ingest_embed"]
        if job_type in ingest_types:
            return self.ingest_queue_url
        return self.ai_queue_url

    async def send_job(self, job_type: str, payload: Dict[str, Any]) -> str:
        """Send job to appropriate queue."""
        queue_url = self._get_queue_url(job_type)

        message = {
            "job_type": job_type,
            "payload": payload,
        }

        try:
            response = self.client.send_message(
                QueueUrl=queue_url,
                MessageBody=json.dumps(message),
                MessageAttributes={
                    "job_type": {
                        "StringValue": job_type,
                        "DataType": "String",
                    },
                },
            )
            logger.debug("Job sent to SQS", job_type=job_type, message_id=response.get("MessageId"))
            return response.get("MessageId")
        except ClientError as e:
            logger.error("Failed to send job to SQS", error=str(e))
            raise InternalError("Failed to queue job")

    async def send_batch_jobs(self, jobs: List[Dict[str, Any]]) -> List[str]:
        """Send multiple jobs in batch (max 10)."""
        if not jobs:
            return []

        # Group by queue
        ingest_jobs = []
        ai_jobs = []

        for job in jobs:
            job_type = job.get("job_type", "")
            queue_url = self._get_queue_url(job_type)
            entry = {
                "Id": str(hash(json.dumps(job)))[:80],  # SQS requires unique IDs
                "MessageBody": json.dumps(job),
                "MessageAttributes": {
                    "job_type": {
                        "StringValue": job_type,
                        "DataType": "String",
                    },
                },
            }
            if queue_url == self.ingest_queue_url:
                ingest_jobs.append(entry)
            else:
                ai_jobs.append(entry)

        message_ids = []

        if ingest_jobs:
            try:
                response = self.client.send_message_batch(
                    QueueUrl=self.ingest_queue_url,
                    Entries=ingest_jobs[:10],  # Max 10 per batch
                )
                for r in response.get("Successful", []):
                    message_ids.append(r["MessageId"])
            except ClientError as e:
                logger.error("Failed to send batch to ingest queue", error=str(e))

        if ai_jobs:
            try:
                response = self.client.send_message_batch(
                    QueueUrl=self.ai_queue_url,
                    Entries=ai_jobs[:10],
                )
                for r in response.get("Successful", []):
                    message_ids.append(r["MessageId"])
            except ClientError as e:
                logger.error("Failed to send batch to AI queue", error=str(e))

        return message_ids

    async def receive_messages(
        self,
        queue_type: str = "ingest",
        max_messages: int = 10,
        wait_time: int = 20,
    ) -> List[Dict[str, Any]]:
        """Receive messages from queue."""
        queue_url = self.ingest_queue_url if queue_type == "ingest" else self.ai_queue_url

        try:
            response = self.client.receive_message(
                QueueUrl=queue_url,
                MaxNumberOfMessages=max_messages,
                WaitTimeSeconds=wait_time,
                MessageAttributeNames=["All"],
            )

            messages = response.get("Messages", [])
            logger.debug("Received messages from SQS", queue=queue_type, count=len(messages))
            return messages
        except ClientError as e:
            logger.error("Failed to receive messages from SQS", error=str(e))
            raise InternalError("Failed to receive messages")

    async def delete_message(self, queue_type: str, receipt_handle: str) -> bool:
        """Delete message from queue after successful processing."""
        queue_url = self.ingest_queue_url if queue_type == "ingest" else self.ai_queue_url

        try:
            self.client.delete_message(
                QueueUrl=queue_url,
                ReceiptHandle=receipt_handle,
            )
            logger.debug("Message deleted from SQS", queue=queue_type)
            return True
        except ClientError as e:
            logger.error("Failed to delete message from SQS", error=str(e))
            return False

    async def change_message_visibility(
        self,
        queue_type: str,
        receipt_handle: str,
        visibility_timeout: int,
    ) -> bool:
        """Change message visibility timeout (for retries)."""
        queue_url = self.ingest_queue_url if queue_type == "ingest" else self.ai_queue_url

        try:
            self.client.change_message_visibility(
                QueueUrl=queue_url,
                ReceiptHandle=receipt_handle,
                VisibilityTimeout=visibility_timeout,
            )
            return True
        except ClientError as e:
            logger.error("Failed to change message visibility", error=str(e))
            return False

    async def get_queue_depth(self, queue_type: str) -> int:
        """Get approximate queue depth."""
        queue_url = self.ingest_queue_url if queue_type == "ingest" else self.ai_queue_url

        try:
            response = self.client.get_queue_attributes(
                QueueUrl=queue_url,
                AttributeNames=["ApproximateNumberOfMessages"],
            )
            return int(response["Attributes"].get("ApproximateNumberOfMessages", 0))
        except ClientError as e:
            logger.error("Failed to get queue depth", error=str(e))
            return 0

    async def get_dlq_depth(self, queue_type: str) -> int:
        """Get dead letter queue depth."""
        # DLQ names follow convention
        dlq_suffix = "-dlq"
        queue_url = self.ingest_queue_url if queue_type == "ingest" else self.ai_queue_url
        dlq_url = queue_url.replace(".fifo", "") + dlq_suffix

        try:
            response = self.client.get_queue_attributes(
                QueueUrl=dlq_url,
                AttributeNames=["ApproximateNumberOfMessages"],
            )
            return int(response["Attributes"].get("ApproximateNumberOfMessages", 0))
        except ClientError as e:
            logger.error("Failed to get DLQ depth", error=str(e))
            return 0


# Global instance
_sqs_client = None


def get_sqs_client() -> SQSClient:
    """Get or create SQSClient singleton."""
    global _sqs_client
    if _sqs_client is None:
        _sqs_client = SQSClient()
    return _sqs_client