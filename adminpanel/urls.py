from django.urls import path
from .views import (
    admin_panel, 
    manage_products, 
    manage_order, 
    manage_inventory, 
    manage_categories, 
    delete_category, 
    edit_category,
    add_product,
    sales_customer_report,
    update_product,
    download_sales_report,
)
urlpatterns = [
    path("", admin_panel, name="admin-panel"),
    path("products/", manage_products, name="products-management"),
    path("orders/", manage_order, name="orders"),
    path("inventory/", manage_inventory, name="inventory"),
    path("categories/", manage_categories, name="category"),
    path("delete_category/<int:pk>/", delete_category, name="delete-category"),
    path("edit_category/<int:pk>/", edit_category, name="edit-category"),
    path("add_product/", add_product, name="add-product"),
    path("reports/sales-customers/", sales_customer_report, name="sales-customer-report"),
    path("products/<int:pk>/update/", update_product, name="update_product"),
    # download report
    path('admin-panel/download-report/',download_sales_report, name='download-sales-report'),


]