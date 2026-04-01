from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from store.models import Product
from django.conf import settings

class Command(BaseCommand):
    help = 'Update is_new status for all existing products based on creation date'

    def handle(self, *args, **options):
        NEW_PRODUCT_DAYS = getattr(settings, 'NEW_PRODUCT_DAYS', 30)
        cutoff_date = timezone.now() - timedelta(days=NEW_PRODUCT_DAYS)
        
        # Mark old products as not new
        old_products = Product.objects.filter(
            created__lt=cutoff_date,
            is_new=True
        )
        old_count = old_products.update(is_new=False)
        
        # Mark recent products as new (if they were incorrectly set to False)
        recent_products = Product.objects.filter(
            created__gte=cutoff_date,
            is_new=False
        )
        recent_count = recent_products.update(is_new=True)
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Updated {old_count} old products to not new, '
                f'{recent_count} recent products to new'
            )
        )