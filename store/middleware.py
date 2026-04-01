from .services.currency_service import CurrencyService

class CurrencyMiddleware:
    """Middleware to handle currency preferences"""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        # Add currency service to request
        request.currency_service = CurrencyService
        
        # Add user's preferred currency to request
        if request.user.is_authenticated:
            request.user_currency = CurrencyService.get_user_currency(request.user)
        else:
            request.user_currency = CurrencyService.get_default_currency()
        
        response = self.get_response(request)
        return response