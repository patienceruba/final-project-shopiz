from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static


admin.site.site_header = "ShopiZ Administration"
admin.site.site_title = "ShopiZ Admin Portal"
admin.site.index_title = "Welcome to ShopiZ Dashboard"


urlpatterns = [
    path('admin/', admin.site.urls),
    path('login/', include('userAuthent.urls')),
    path('', include('store.urls')),
    path("payment/", include('momoapi.urls')),
    path('accounts/', include('allauth.urls')),
    path("admin_panel", include('adminpanel.urls')),
    path('messages',include("messages.urls")),
    path('report', include('customer_report.urls'))
    
]
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    
    
