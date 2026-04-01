from decimal import Decimal
from django.core.cache import cache
from django.utils import timezone
from ..models import Currency, CurrencyConversionCache

class CurrencyService:
    """Service class for handling currency operations"""
    
    CACHE_TIMEOUT = 3600  # 1 hour in seconds
    
    @classmethod
    def get_base_currency(cls):
        """Get the base currency (RWF)"""
        return Currency.objects.filter(base_currency=True).first()
    
    @classmethod
    def get_default_currency(cls):
        """Get the default display currency"""
        return Currency.objects.filter(is_default=True).first()
    
    @classmethod
    def get_user_currency(cls, user):
        """Get user's preferred currency"""
        if user.is_authenticated and hasattr(user, 'currency_preference'):
            pref = user.currency_preference
            if pref.auto_detect:
                # Auto-detect based on IP or location
                # For now, return default
                return cls.get_default_currency()
            return pref.currency
        return cls.get_default_currency()
    
    @classmethod
    def get_exchange_rate(cls, from_currency, to_currency):
        """Get exchange rate between two currencies"""
        if from_currency == to_currency:
            return Decimal('1.0')
        
        # Check cache first
        cache_key = f"exchange_rate_{from_currency.code}_{to_currency.code}"
        cached_rate = cache.get(cache_key)
        if cached_rate:
            return Decimal(str(cached_rate))
        
        # Check database cache
        cache_entry = CurrencyConversionCache.objects.filter(
            from_currency=from_currency,
            to_currency=to_currency,
            expires_at__gt=timezone.now()
        ).first()
        
        if cache_entry:
            cache.set(cache_key, float(cache_entry.rate), cls.CACHE_TIMEOUT)
            return cache_entry.rate
        
        # Calculate rate
        if from_currency.base_currency:
            rate = to_currency.exchange_rate
        elif to_currency.base_currency:
            rate = Decimal('1.0') / from_currency.exchange_rate
        else:
            # Convert through base currency
            rate = to_currency.exchange_rate / from_currency.exchange_rate
        
        # Store in cache
        cache.set(cache_key, float(rate), cls.CACHE_TIMEOUT)
        
        # Store in database cache
        CurrencyConversionCache.objects.update_or_create(
            from_currency=from_currency,
            to_currency=to_currency,
            defaults={
                'rate': rate,
                'expires_at': timezone.now() + timezone.timedelta(hours=1)
            }
        )
        
        return rate
    
    @classmethod
    def convert_amount(cls, amount, from_currency, to_currency):
        """Convert amount from one currency to another"""
        if from_currency == to_currency:
            return amount
        
        rate = cls.get_exchange_rate(from_currency, to_currency)
        return amount * rate
    
    @classmethod
    def format_amount(cls, amount, currency=None, user=None):
        """Format amount with currency symbol"""
        if not currency:
            if user:
                currency = cls.get_user_currency(user)
            else:
                currency = cls.get_default_currency()
        
        if not currency:
            return f"RWF {amount:,.0f}"
        
        return currency.format_amount(amount)