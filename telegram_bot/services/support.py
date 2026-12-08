from asgiref.sync import sync_to_async
from core.models import SupportTicket

@sync_to_async
def get_open_tickets():
    return list(
        SupportTicket.objects.filter(status="open")
        .order_by("-created_at")
        .values("id", "subject", "message", "user__telegram_id")[:10]
    )

@sync_to_async
def get_ticket(ticket_id):
    return SupportTicket.objects.filter(
        id=ticket_id,
        status__in=["open", "in_review"]
    ).values("id", "subject", "user__telegram_id").first()

@sync_to_async
def close_ticket(ticket_id):
    return SupportTicket.objects.filter(
        id=ticket_id,
        status__in=["open", "in_review"]
    ).update(status="resolved")
