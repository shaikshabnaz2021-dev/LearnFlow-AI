# LearnFlow AI - Webhooks Routes
# Webhook endpoints for external integrations

from fastapi import APIRouter, Header, HTTPException, Request, status

from src.infrastructure.billing.razorpay import get_razorpay_service
from src.infrastructure.billing.service import WebhookEventProcessor
from src.shared import get_logger

router = APIRouter(prefix="/webhooks", tags=["Billing Webhooks"])
logger = get_logger("billing_webhook")


@router.post(
    "/razorpay",
    status_code=status.HTTP_200_OK,
    summary="Razorpay webhook endpoint",
)
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str = Header(..., alias="X-Razorpay-Signature"),
) -> dict[str, str]:
    """
    Handle incoming Razorpay webhooks.

    Verifies signature, processes event, and emits domain events.
    """
    # Get raw payload
    payload = await request.body()

    # Get signature from header
    signature = x_razorpay_signature

    if not signature:
        logger.warning("Missing X-Razorpay-Signature header")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing signature header",
        )

    try:
        # Process webhook through Razorpay service
        razorpay_service = get_razorpay_service()
        event = razorpay_service.handle_webhook(payload, signature)

        # Process event and emit domain events
        processor = WebhookEventProcessor()
        domain_events = await processor.process(event)

        # TODO: Emit domain events to message bus / event store
        # for domain_event in domain_events:
        #     await event_bus.publish(domain_event)

        logger.info("Webhook processed successfully", event_type=event.get("event_type"))

        return {"status": "ok"}

    except Exception as e:
        logger.error("Webhook processing failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Webhook processing failed: {e!s}",
        )


# Health check for webhook endpoint
@router.get("/razorpay/health", tags=["Health"])
async def webhook_health() -> dict:
    return {"status": "healthy", "endpoint": "razorpay_webhook"}
