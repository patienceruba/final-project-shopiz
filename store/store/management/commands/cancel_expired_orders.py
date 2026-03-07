from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from store.models import Order

class Command(BaseCommand):
    help = "Cancel pending orders older than 24 hours"

    def handle(self, *args, **options):
        expiry_time = timezone.now() - timedelta(hours=24)

        expired_orders = Order.objects.filter(
            status='pending',
            created_at__lt=expiry_time
        )

        count = expired_orders.update(status='cancelled')

        self.stdout.write(
            self.style.SUCCESS(f"{count} expired orders cancelled")
        )