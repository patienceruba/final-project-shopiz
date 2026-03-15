from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test,login_required
from django.contrib import messages
from store.models import Product, Category, Order, ProductImage, OrderItem
from momoapi.models import Transaction
from userAuthent.models import CustomUser
from django.contrib.admin.views.decorators import staff_member_required
from django.utils.text import slugify
import uuid
from django.db.models import Sum, Count, F, Q, FloatField, ExpressionWrapper
from django.utils import timezone
from datetime import timedelta




def is_staff_user(user):
    return user.is_authenticated and user.is_staff

def is_vendor_user(user):
    return user.is_authenticated and getattr(user, 'role', None) == 'vendor'

def is_admin_user(user):
    return user.is_authenticated and getattr(user, 'role', None) == 'admin'


def is_vendor_or_admin(user):
    return getattr(user, 'role', None) in ['vendor', 'admin']

# ----------------------
# admin_panel
# ----------------------
@user_passes_test(is_vendor_or_admin)
def admin_panel(request):
    # Only vendor's products
    products_count = Product.objects.filter(created_by=request.user).count()
    
    # Categories can still show all (optional)
    categories_count = Category.objects.count()
    
    # Only orders that include this vendor's products
    orders_count = Order.objects.filter(orderitem__product__created_by=request.user).distinct().count()
    
    # Vendors usually don't manage users, so maybe show clients who ordered their products
    users_count = CustomUser.objects.filter(orders__orderitem__product__created_by=request.user).distinct().count()

    context = {
        "products_count": products_count,
        "categories_count": categories_count,
        "orders_count": orders_count,
        "users_count": users_count
    }

    return render(request, "admin_panel/admin_panel.html", context)


@user_passes_test(is_vendor_user)
def manage_products(request):
    # Only products created by this vendor
    products = Product.objects.filter(created_by=request.user)
    return render(request, "admin_panel/manage_products.html", {"products": products})



# -------------------------
# manage orders
# -------------------------
# @user_passes_test(is_vendor_user)
# def manage_order(request):
#     # Get only orders that include products created by this vendor
#     orders = Order.objects.filter(
#         orderitem__product__created_by=request.user
#     ).distinct().order_by('-created_at')

#     for order in orders:
#         # Keep only the items that belong to this vendor
#         vendor_items = [
#             item for item in order.orderitem_set.all()
#             if item.product.created_by == request.user
#         ]

#         # Calculate total for vendor's items only
#         total = sum(item.product.price * item.quantity for item in vendor_items)
#         order.total = total

#         # Attach transaction info if exists
#         if hasattr(order, 'payment_transaction') and order.payment_transaction:
#             order.transaction_id = order.payment_transaction.external_id
#             order.transaction_phone = order.payment_transaction.phone_number
#         else:
#             order.transaction_id = None
#             order.transaction_phone = None

#         # Attach only vendor's items
#         order.items = [{
#             'name': item.product.title,
#             'quantity': item.quantity,
#             'price': float(item.product.price),
#             'subtotal': float(item.product.price) * item.quantity
#         } for item in vendor_items]

#     context = {
#         'orders': orders
#     }
#     return render(request, 'admin_panel/manage_orders.html', context)
@user_passes_test(is_vendor_user)
def manage_order(request):
    # Handle POST request for status update
    if request.method == 'POST':
        order_id = request.POST.get('order_id')
        new_status = request.POST.get('status')
        
        if order_id and new_status:
            try:
                # Get the order and verify it contains vendor's products
                order = Order.objects.filter(
                    id=order_id,
                    orderitem__product__created_by=request.user
                ).distinct().first()
                
                if order:
                    # Update status
                    order.status = new_status
                    order.save()
                    messages.success(request, f'Order #{order_id} status updated to {new_status}')
                else:
                    messages.error(request, 'Order not found or you do not have permission to update it')
            except Exception as e:
                messages.error(request, f'Error updating order: {str(e)}')
            
            return redirect('manage_order')
    
    # Your existing GET logic here
    orders = Order.objects.filter(
        orderitem__product__created_by=request.user
    ).distinct().order_by('-created_at')

    # Calculate counts for summary cards
    pending_count = orders.filter(status='pending').count()
    processing_count = orders.filter(status='processing').count()
    delivered_count = orders.filter(status='delivered').count()
    total_revenue = 0

    for order in orders:
        # Keep only the items that belong to this vendor
        vendor_items = [
            item for item in order.orderitem_set.all()
            if item.product.created_by == request.user
        ]

        # Calculate total for vendor's items only
        total = sum(item.product.price * item.quantity for item in vendor_items)
        order.total = total
        total_revenue += total

        # Attach transaction info if exists
        if hasattr(order, 'payment_transaction') and order.payment_transaction:
            order.transaction_id = order.payment_transaction.external_id
            order.transaction_phone = order.payment_transaction.phone_number
        else:
            order.transaction_id = None
            order.transaction_phone = None

        # Attach only vendor's items
        order.items = [{
            'name': item.product.title,
            'quantity': item.quantity,
            'price': float(item.product.price),
            'subtotal': float(item.product.price) * item.quantity
        } for item in vendor_items]

    context = {
        'orders': orders,
        'pending_count': pending_count,
        'processing_count': processing_count,
        'delivered_count': delivered_count,
        'total_revenue': total_revenue,
    }
    return render(request, 'admin_panel/manage_orders.html', context)



# -----------------------
# Inventory Management
# -----------------------
@user_passes_test(is_vendor_user)
def manage_inventory(request):
    # Only show products created by the logged-in vendor
    inventory = Product.objects.filter(created_by=request.user).order_by('-created')
    categories = Category.objects.all()  # categories can stay global

    error = None

    if request.method == 'POST':
        title = request.POST.get('title')
        sku = request.POST.get('sku')
        quantity = request.POST.get('quantity')
        price = request.POST.get('price')
        category_id = request.POST.get('category')
        discount = request.FILES.get('discount')

        # Validate required fields
        if title and sku and quantity and price:
            try:
                category = Category.objects.get(id=category_id) if category_id else None

                # Create product assigned to this vendor
                product = Product(
                    title=title,
                    sku=sku,
                    quantity=int(quantity),
                    price=float(price),
                    created_by=request.user,
                    category=category,
                    in_stock=int(quantity) > 0,
                    discount=discount
                )
                product.save()
                return redirect('manage_inventory')
            except Category.DoesNotExist:
                error = "Invalid category selected."
        else:
            error = "Please fill all required fields."

    context = {
        'inventory': inventory,
        'categories': categories,
        'error': error
    }
    return render(request, 'admin_panel/manage_inventory.html', context)


# -----------------------
# category management
# -----------------------


@user_passes_test(is_admin_user)
def manage_categories(request):
    categories = Category.objects.all().order_by('name')
    error = None

    if request.method == 'POST':
        name = request.POST.get('name')
        slug = request.POST.get('slug')
        image = request.FILES.get('image')

        if name and slug:
            # Prevent duplicate slug
            if Category.objects.filter(slug=slug).exists():
                error = "Slug already exists. Choose another one."
            else:
                Category.objects.create(name=name, slug=slug, image=image)
                return redirect('category')
        else:
            error = "Please fill all required fields."

    context = {
        'categories': categories,
        'error': error
    }
    return render(request, 'admin_panel/manage_categories.html', context)

# ----------------------
# delete categoty
# ----------------------
@user_passes_test(is_vendor_user)
def delete_category(request, pk):
    category = get_object_or_404(Category, id=pk)
    category.delete()
    return redirect('category')



# ---------------------
# edit
# ---------------------


@user_passes_test(is_admin_user)
def edit_category(request, pk):
    category = get_object_or_404(Category, pk=pk)
    error = None

    if request.method == 'POST':
        name = request.POST.get('name')
        slug = request.POST.get('slug')
        image = request.FILES.get('image')
        

        if name and slug:
            category.name = name
            category.slug = slug
            if image:
                category.image = image
            category.save()
            return redirect('category')
        else:
            error = "Please fill all required fields."

    context = {'category': category, 'error': error}
    return render(request, 'admin_panel/edit_category.html', context)

# ------------------------
# Product management part
# ------------------------


from datetime import timedelta, datetime

@user_passes_test(is_vendor_user)
def add_product(request):
    categories = Category.objects.all()
    inventory = Product.objects.all().order_by('-created')
    error = None

    if request.method == 'POST':
        title = request.POST.get('title')
        sku = request.POST.get('sku')
        description = request.POST.get('description')
        quantity = request.POST.get('quantity')
        price = request.POST.get('price')
        category_id = request.POST.get('category')
        discount = request.POST.get('discount') 
        discount_days = request.POST.get('discount_days')  
        image = request.FILES.get('image')
        is_featured_product.request= request.POST.get("is_featured") == "off"
        

        # Validate required fields
        if not (title and quantity and price and category_id):
            error = "All required fields must be filled."
            return render(request, 'admin_panel/manage_inventory.html', {
                'error': error,
                'categories': categories,
                'inventory': inventory
            })
        discount_end = None
        if discount and discount_days:
            try:
                days = int(discount_days)
                discount_end = timezone.now() + timedelta(days=days)
            except ValueError:
                error = "Discount days must be a valid number."
                # render form with error...

        try:
            category = Category.objects.get(id=category_id)

            # Generate unique slug
            slug = f"{slugify(title)}-{uuid.uuid4().hex[:8]}"

            # Create product
            product = Product.objects.create(
                title=title,
                sku=sku,
                description=description,
                quantity=int(quantity),
                price=float(price),
                category=category,
                discount=float(discount) if discount else 0,
                discount_end=discount_end,
                slug=slug,
                created_by=request.user,
                is_featured=is_featured_product,
            )

            # Save image if uploaded
            if image:
                ProductImage.objects.create(product=product, image=image)

            return redirect('inventory')

        except Category.DoesNotExist:
            error = "Invalid category selected."
        except ValueError:
            error = "Discount and discount days must be numbers."

    return render(request, 'admin_panel/manage_inventory.html', {
        'error': error,
        'categories': categories,
        'inventory': inventory
    })

# -------------------------
# sales and customer report
# -------------------------


from django.db.models import Sum, Count, F, ExpressionWrapper, FloatField, Q
from django.utils import timezone
from datetime import timedelta

@user_passes_test(is_vendor_user)
def sales_customer_report(request):
    # Orders including products from this vendor
    orders = Order.objects.filter(
        orderitem__product__created_by=request.user
    ).distinct().select_related("user").prefetch_related("orderitem_set__product").order_by('-created_at')

    # Calculate total for each order manually (vendor's products only)
    for order in orders:
        order.total = sum(
            item.product.price * item.quantity
            for item in order.orderitem_set.all()
            if item.product.created_by == request.user
        )

    # Total sales: sum only Completed orders
    total_sales = sum(order.total for order in orders if order.status == "Completed")

    # Total orders excluding Canceled
    total_orders = orders.exclude(status="Canceled").count()

    # Customers: only those who bought vendor's products
    customers = CustomUser.objects.filter(
        role="client",
        order__orderitem__product__created_by=request.user
    ).distinct().annotate(
        total_orders=Count(
            "order",
            filter=Q(order__orderitem__product__created_by=request.user, order__status__in=["Pending", "Completed"])
        ),
        total_spent=Sum(
            ExpressionWrapper(
                F("order__orderitem__quantity") * F("order__orderitem__product__price"),
                output_field=FloatField()
            ),
            filter=Q(order__orderitem__product__created_by=request.user, order__status__in=["Pending", "Completed"])
        )
    )

    # Ensure totals for customers without orders
    for customer in customers:
        if customer.total_orders is None:
            customer.total_orders = 0
        if customer.total_spent is None:
            customer.total_spent = 0.0

    total_customers = customers.count()

    # Prepare sales chart data (last 7 days)
    last_7_days = [timezone.now().date() - timedelta(days=i) for i in range(6, -1, -1)]
    sales_labels = [d.strftime("%Y-%m-%d") for d in last_7_days]
    sales_data = []
    for day in last_7_days:
        day_total = sum(
            item.product.price * item.quantity
            for order in orders.filter(created_at__date=day, status="Completed")
            for item in order.orderitem_set.all()
            if item.product.created_by == request.user
        )
        sales_data.append(float(day_total))

    context = {
        "orders": orders,
        "total_sales": total_sales,
        "total_orders": total_orders,
        "customers": customers,
        "total_customers": total_customers,
        "sales_labels": sales_labels,
        "sales_data": sales_data,
    }

    return render(request, "admin_panel/sales_customer_report.html", context)


# ---------------------------
# Update item
# ---------------------------





@user_passes_test(is_vendor_user)
def update_product(request, pk):
    # Ensure the product belongs to the current vendor
    product = get_object_or_404(Product, id=pk, created_by=request.user)
    categories = Category.objects.all()

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        sku = request.POST.get("sku", "").strip()
        description = request.POST.get("description", "").strip()
        quantity = request.POST.get("quantity")
        price = request.POST.get("price")
        category_id = request.POST.get("category")
        discount = request.POST.get("discount")
        discount_days = request.POST.get("discount_days")
        is_active = request.POST.get("is_active") == "on"
        is_featured_product = request.POST.get("is_featured") == "on"
        images = request.FILES.getlist("images")

        # Required fields validation
        if not (title and price and quantity and category_id):
            messages.error(request, "All required fields must be filled.")
            return redirect("update_product", pk=product.id)
        discount_end = None
        if discount and discount_days:
            try:
                days = int(discount_days)
                discount_end = timezone.now() + timedelta(days=days)
            except ValueError:
                error = "Discount days must be a valid number."
                # render form with error...

        try:
            category = Category.objects.get(id=category_id)

            # SKU uniqueness check among this vendor's products
            if sku and Product.objects.exclude(id=product.id).filter(sku=sku, created_by=request.user).exists():
                messages.error(request, f"SKU '{sku}' already exists. Please choose another.")
                return redirect("update_product", pk=product.id)

            # Update product fields
            product.title = title
            product.sku = sku if sku else product.sku
            product.description = description
            product.quantity = int(quantity)
            product.price = float(price)
            product.category = category
            product.is_active = is_active
            product.is_featured = is_featured_product
            product.discount = float(discount) if discount else None
            product.in_stock = product.quantity > 0
            
            # Set discount end date if discount_days is provided
            if discount_days:
                product.discount_end = discount_end
            else:
                product.discount_end_date = None

            product.save()

            # Handle new images
            if images:
                for img in images:
                    ProductImage.objects.create(product=product, image=img)

            messages.success(request, f"Product '{product.title}' updated successfully.")
            return redirect("inventory")

        except Category.DoesNotExist:
            messages.error(request, "Invalid category selected.")

    return render(request, "admin_panel/update_product.html", {
        "product": product,
        "categories": categories,
    })



# ---------------------------
# report
# ---------------------------
from io import BytesIO
from decimal import Decimal
from django.http import FileResponse
from django.db.models import Count, Sum, F, DecimalField, ExpressionWrapper
from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.units import inch

from store.models import Category, Product, Order, OrderItem
from userAuthent.models import CustomUser

from io import BytesIO
from decimal import Decimal
from django.http import FileResponse
from django.db.models import Count, Sum, F, DecimalField, ExpressionWrapper, Q
from django.utils import timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.units import inch

from store.models import Category, Product, OrderItem
from userAuthent.models import CustomUser
from django.contrib.auth.decorators import user_passes_test

def is_vendor_user(user):
    return user.is_authenticated and getattr(user, 'role', None) == 'vendor'

# @user_passes_test(is_vendor_user)
# def download_sales_report(request):
#     buffer = BytesIO()
#     doc = SimpleDocTemplate(
#         buffer, pagesize=A4, topMargin=40, bottomMargin=40, leftMargin=50, rightMargin=50
#     )
#     elements = []
#     styles = getSampleStyleSheet()

#     # Custom heading style
#     title_style = ParagraphStyle(
#         'Title',
#         fontSize=18,
#         alignment=1,  # Center
#         spaceAfter=20,
#         textColor=colors.HexColor("#0A0A0A")
#     )

#     section_title = ParagraphStyle(
#         'SectionTitle',
#         fontSize=14,
#         textColor=colors.HexColor("#007B5E"),
#         spaceAfter=8,
#         spaceBefore=15,
#         leading=18,
#         underlineWidth=1,
#         underlineColor=colors.grey
#     )

#     normal = styles["BodyText"]

#     # ----------------------
#     # TITLE
#     # ----------------------
#     elements.append(Paragraph("Sales & Customer Report", title_style))
#     elements.append(Paragraph(f"Generated on {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}", normal))
#     elements.append(Spacer(1, 12))

#     # ----------------------
#     # CATEGORY SUMMARY
#     # ----------------------
#     elements.append(Paragraph("Category Summary", section_title))
#     categories = Category.objects.annotate(
#         total_products=Count('products', filter=Q(products__created_by=request.user))
#     )
#     cat_data = [["Category", "Total Products"]]
#     for c in categories:
#         cat_data.append([c.name, c.total_products])

#     cat_table = Table(cat_data, hAlign='LEFT')
#     cat_table.setStyle(TableStyle([
#         ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#e6f4ea")),
#         ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor("#0a5139")),
#         ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
#         ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#         ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
#     ]))
#     elements.append(cat_table)

#     # ----------------------
#     # PRODUCT SUMMARY
#     # ----------------------
#     elements.append(Paragraph("Product Summary", section_title))
#     vendor_products = Product.objects.filter(created_by=request.user)
#     total_products = vendor_products.count()
#     total_stock = vendor_products.aggregate(Sum('quantity'))['quantity__sum'] or 0
#     total_value = vendor_products.aggregate(
#         total=Sum(F('price') * F('quantity'), output_field=DecimalField())
#     )['total'] or Decimal('0.00')

#     prod_data = [
#         ["Total Products", total_products],
#         ["Total Stock Units", total_stock],
#         ["Inventory Value (RWF)", f"{total_value:.2f}"]
#     ]
#     prod_table = Table(prod_data, hAlign='LEFT')
#     prod_table.setStyle(TableStyle([
#         ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
#         ('BACKGROUND', (0, 0), (-1, 0), colors.whitesmoke),
#         ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
#     ]))
#     elements.append(prod_table)

#     # ----------------------
#     # SALES SUMMARY
#     # ----------------------
#     elements.append(Paragraph("Sales Summary", section_title))
#     vendor_orders = OrderItem.objects.filter(product__created_by=request.user)
#     total_sales = vendor_orders.aggregate(
#         total_revenue=Sum(
#             ExpressionWrapper(F('quantity') * F('product__price'), output_field=DecimalField())
#         )
#     )['total_revenue'] or Decimal('0.00')
#     total_orders = vendor_orders.values('order').distinct().count()
#     completed_orders = vendor_orders.filter(order__status='Completed').values('order').distinct().count()

#     sales_data = [
#         ["Total Orders", total_orders],
#         ["Completed Orders", completed_orders],
#         ["Total Sales Revenue (RWF)", f"{total_sales:.2f}"]
#     ]
#     sales_table = Table(sales_data, hAlign='LEFT')
#     sales_table.setStyle(TableStyle([
#         ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
#         ('BACKGROUND', (0, 0), (-1, 0), colors.whitesmoke),
#         ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
#     ]))
#     elements.append(sales_table)

#     # ----------------------
#     # TOP PRODUCTS
#     # ----------------------
#     elements.append(Paragraph("Top Selling Products", section_title))
#     top_products = vendor_orders.values('product__title').annotate(total_sold=Sum('quantity')).order_by('-total_sold')[:5]
#     top_data = [["Product", "Units Sold"]]
#     for t in top_products:
#         top_data.append([t['product__title'], t['total_sold']])
#     top_table = Table(top_data, hAlign='LEFT')
#     top_table.setStyle(TableStyle([
#         ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f2f2f2")),
#         ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
#         ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
#         ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#     ]))
#     elements.append(top_table)

#     # ----------------------
#     # BUILD PDF
#     # ----------------------
#     doc.build(elements)
#     buffer.seek(0)
#     return FileResponse(buffer, as_attachment=True, filename="vendor_sales_report.pdf")


#     # ----------------------------------------------------------------
#     # PRODUCT SUMMARY
#     # ----------------------------------------------------------------
#     elements.append(Paragraph("Product Summary", section_title))
#     total_products = Product.objects.count()
#     total_stock = Product.objects.aggregate(Sum('quantity'))['quantity__sum'] or 0
#     total_value = Product.objects.aggregate(
#         total=Sum(F('price') * F('quantity'), output_field=DecimalField())
#     )['total'] or Decimal('0.00')

#     prod_data = [
#         ["Total Products", total_products],
#         ["Total Stock Units", total_stock],
#         ["Inventory Value (RWF)", f"{total_value:.2f}"]
#     ]
#     prod_table = Table(prod_data, hAlign='LEFT')
#     prod_table.setStyle(TableStyle([
#         ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
#         ('BACKGROUND', (0, 0), (-1, 0), colors.whitesmoke),
#         ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
#     ]))
#     elements.append(prod_table)

#     # ----------------------------------------------------------------
#     # SALES SUMMARY
#     # ----------------------------------------------------------------
#     elements.append(Paragraph("Sales Summary", section_title))
#     total_sales = (
#         OrderItem.objects.aggregate(
#             total_revenue=Sum(
#                 ExpressionWrapper(F('quantity') * F('product__price'), output_field=DecimalField())
#             )
#         )['total_revenue'] or Decimal('0.00')
#     )
#     total_orders = Order.objects.count()
#     completed_orders = Order.objects.filter(status='completed').count()

#     sales_data = [
#         ["Total Orders", total_orders],
#         ["Completed Orders", completed_orders],
#         ["Total Sales Revenue (RWF)", f"{total_sales:.2f}"]
#     ]
#     sales_table = Table(sales_data, hAlign='LEFT')
#     sales_table.setStyle(TableStyle([
#         ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
#         ('BACKGROUND', (0, 0), (-1, 0), colors.whitesmoke),
#         ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
#     ]))
#     elements.append(sales_table)

#     # Top Products
#     elements.append(Paragraph("Top Selling Products", section_title))
#     top_products = (
#         OrderItem.objects.values('product__title')
#         .annotate(total_sold=Sum('quantity'))
#         .order_by('-total_sold')[:5]
#     )
#     top_data = [["Product", "Units Sold"]]
#     for t in top_products:
#         top_data.append([t['product__title'], t['total_sold']])
#     top_table = Table(top_data, hAlign='LEFT')
#     top_table.setStyle(TableStyle([
#         ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f2f2f2")),
#         ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
#         ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
#         ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#     ]))
#     elements.append(top_table)

#     # ----------------------------------------------------------------
#     # CUSTOMER SUMMARY
#     # ----------------------------------------------------------------
#     elements.append(Paragraph("Customer Summary", section_title))
#     users = CustomUser.objects.filter(is_active=True)
#     total_users = users.count()
#     elements.append(Paragraph(f"<b>Active Customers:</b> {total_users}", normal))

#     # ----------------------------------------------------------------
#     # REVENUE BY CATEGORY
#     # ----------------------------------------------------------------
#     elements.append(Paragraph("Revenue by Category", section_title))
#     category_revenue = (
#         OrderItem.objects.values('product__category__name')
#         .annotate(
#             total=Sum(
#                 ExpressionWrapper(F('quantity') * F('product__price'), output_field=DecimalField())
#             )
#         )
#         .order_by('-total')
#     )
#     rev_data = [["Category", "Revenue (RWF)"]]
#     for r in category_revenue:
#         rev_data.append([r['product__category__name'], f"{r['total']:.2f}"])

#     rev_table = Table(rev_data, hAlign='LEFT')
#     rev_table.setStyle(TableStyle([
#         ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#e6f4ea")),
#         ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor("#0a5139")),
#         ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
#         ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#     ]))
#     elements.append(rev_table)

#     # ----------------------------------------------------------------
#     # Build PDF
#     # ----------------------------------------------------------------
#     doc.build(elements)
#     buffer.seek(0)
#     return FileResponse(buffer, as_attachment=True, filename="sales_report.pdf")


from io import BytesIO
from decimal import Decimal
from django.db.models import Sum, F, ExpressionWrapper, Count, Q, DecimalField
from django.http import FileResponse
from django.utils import timezone
from django.contrib.auth.decorators import user_passes_test
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors

from store.models import Category, Product, OrderItem, Order
from userAuthent.models import CustomUser

@user_passes_test(is_vendor_user)
def download_sales_report(request):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, topMargin=40, bottomMargin=40, leftMargin=50, rightMargin=50
    )
    elements = []
    styles = getSampleStyleSheet()

    # Custom heading style
    title_style = ParagraphStyle(
        'Title',
        fontSize=18,
        alignment=1,  # Center
        spaceAfter=20,
        textColor=colors.HexColor("#0A0A0A")
    )

    section_title = ParagraphStyle(
        'SectionTitle',
        fontSize=14,
        textColor=colors.HexColor("#007B5E"),
        spaceAfter=8,
        spaceBefore=15,
        leading=18,
        underlineWidth=1,
        underlineColor=colors.grey
    )

    normal = styles["BodyText"]

    # ----------------------
    # TITLE
    # ----------------------
    elements.append(Paragraph("Sales & Customer Report", title_style))
    elements.append(Paragraph(f"Generated on {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}", normal))
    elements.append(Spacer(1, 12))

    # ----------------------
    # CATEGORY SUMMARY
    # ----------------------
    elements.append(Paragraph("Category Summary", section_title))
    categories = Category.objects.annotate(
        total_products=Count('products', filter=Q(products__created_by=request.user))
    )
    cat_data = [["Category", "Total Products"]]
    for c in categories:
        cat_data.append([c.name, c.total_products])

    cat_table = Table(cat_data, hAlign='LEFT')
    cat_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#e6f4ea")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor("#0a5139")),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
    ]))
    elements.append(cat_table)

    # ----------------------
    # PRODUCT SUMMARY
    # ----------------------
    elements.append(Paragraph("Product Summary", section_title))
    vendor_products = Product.objects.filter(created_by=request.user)
    total_products = vendor_products.count()
    total_stock = vendor_products.aggregate(Sum('quantity'))['quantity__sum'] or 0
    total_value = vendor_products.aggregate(
        total=Sum(F('price') * F('quantity'), output_field=DecimalField())
    )['total'] or Decimal('0.00')

    prod_data = [
        ["Total Products", total_products],
        ["Total Stock Units", total_stock],
        ["Inventory Value (RWF)", f"{total_value:.2f}"]
    ]
    prod_table = Table(prod_data, hAlign='LEFT')
    prod_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('BACKGROUND', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ]))
    elements.append(prod_table)

    # ----------------------
    # SALES SUMMARY BY STATUS
    # ----------------------
    elements.append(Paragraph("Sales Summary by Order Status", section_title))
    vendor_orders = OrderItem.objects.filter(product__created_by=request.user)

    # Use lowercase status for matching exactly how it's stored
    status_list = ['pending', 'completed', 'canceled']
    status_counts = {}
    status_revenue = {}

    for status in status_list:
        status_counts[status] = vendor_orders.filter(order__status__iexact=status).values('order').distinct().count()
        status_revenue[status] = vendor_orders.filter(order__status__iexact=status).aggregate(
            total=Sum(
                ExpressionWrapper(F('quantity') * F('product__price'), output_field=DecimalField())
            )
        )['total'] or Decimal('0.00')

    sales_data = [
        ["Order Status", "Number of Orders", "Revenue (RWF)"],
        ["Pending", status_counts['pending'], f"{status_revenue['pending']:.2f}"],
        ["Completed", status_counts['completed'], f"{status_revenue['completed']:.2f}"],
        ["Canceled", status_counts['canceled'], f"{status_revenue['canceled']:.2f}"],
        ["Total", sum(status_counts.values()), f"{sum(status_revenue.values()):.2f}"]
    ]

    sales_table = Table(sales_data, hAlign='LEFT')
    sales_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f0f4f8")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor("#0a2a4a")),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
    ]))
    elements.append(sales_table)


    # ----------------------
    # TOP PRODUCTS
    # ----------------------
    elements.append(Paragraph("Top Selling Products", section_title))
    top_products = vendor_orders.values('product__title').annotate(total_sold=Sum('quantity')).order_by('-total_sold')[:5]
    top_data = [["Product", "Units Sold"]]
    for t in top_products:
        top_data.append([t['product__title'], t['total_sold']])
    top_table = Table(top_data, hAlign='LEFT')
    top_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f2f2f2")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ]))
    elements.append(top_table)

    # ----------------------
    # CUSTOMER SUMMARY
    # ----------------------
    elements.append(Paragraph("Customer Summary", section_title))
    users = CustomUser.objects.filter(is_active=True)
    total_users = users.count()
    elements.append(Paragraph(f"<b>Active Customers:</b> {total_users}", normal))

    # ----------------------
    # REVENUE BY CATEGORY
    # ----------------------
    elements.append(Paragraph("Revenue by Category", section_title))
    category_revenue = (
        OrderItem.objects.values('product__category__name')
        .annotate(
            total=Sum(
                ExpressionWrapper(F('quantity') * F('product__price'), output_field=DecimalField())
            )
        )
        .order_by('-total')
    )
    rev_data = [["Category", "Revenue (RWF)"]]
    for r in category_revenue:
        rev_data.append([r['product__category__name'], f"{r['total']:.2f}"])

    rev_table = Table(rev_data, hAlign='LEFT')
    rev_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#e6f4ea")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor("#0a5139")),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
    ]))
    elements.append(rev_table)

    # ----------------------
    # BUILD PDF
    # ----------------------
    doc.build(elements)
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename="vendor_sales_report.pdf")
