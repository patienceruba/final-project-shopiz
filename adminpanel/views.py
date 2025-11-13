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




def is_staff_user(user):
    return user.is_authenticated and user.is_staff

def is_admin_user(user):
    return user.is_authenticated and getattr(user, 'role', None) == 'admin'

from django.contrib.auth.decorators import user_passes_test

# ----------------------
# admin_panel
# ----------------------
@user_passes_test(is_admin_user)
def admin_panel(request):
    products_count = Product.objects.count()
    categories_count = Category.objects.count()
    orders_count = Order.objects.count()
    users_count = CustomUser.objects.count()

    context = {
        "products_count": products_count,
        "categories_count": categories_count,
        "orders_count":orders_count,
        "users_count":users_count
    }

    return render(request, "admin_panel/admin_panel.html", context)


@user_passes_test(is_admin_user)
def manage_products(request):
    products = Product.objects.all()
    return render(request, "admin_panel/manage_products.html", {"products": products})



# -------------------------
# manage orders
# -------------------------
@user_passes_test(is_admin_user)
def manage_order(request):
    orders = Order.objects.all().order_by('-created_at')

    for order in orders:
        # Calculate total
        total = sum(item.product.price * item.quantity for item in order.orderitem_set.all())
        order.total = total

        # Attach transaction info if exists
        if hasattr(order, 'payment_transaction') and order.payment_transaction:
            order.transaction_id = order.payment_transaction.external_id
            order.transaction_phone = order.payment_transaction.phone_number
        else:
            order.transaction_id = None
            order.transaction_phone = None

        # Attach order items list
        order.items = [{
            'name': item.product.title,
            'quantity': item.quantity,      # <-- quantity included
            'price': float(item.product.price),
            'subtotal': float(item.product.price) * item.quantity
        } for item in order.orderitem_set.all()]

    context = {
        'orders': orders
    }
    return render(request, 'admin_panel/manage_orders.html', context)




# -----------------------
# Inventory Management
# -----------------------
@user_passes_test(is_admin_user)
def manage_inventory(request):
    inventory = Product.objects.all().order_by('-created')  # show latest first
    categories = Category.objects.all()  # optional if you want a category dropdown

    if request.method == 'POST':
        title = request.POST.get('title')
        sku = request.POST.get('sku')
        quantity = request.POST.get('quantity')
        price = request.POST.get('price')
        category_id = request.POST.get('category')  

        # Validate required fields
        if title and sku and quantity and price:
            product = Product(
                title=title,
                sku=sku,
                quantity=int(quantity),
                price=float(price),
                created_by=request.user,
                category=Category.objects.get(id=category_id) if category_id else None
            )
            # Set in_stock automatically
            product.in_stock = product.quantity > 0
            product.save()
            return redirect('manage_inventory')
        else:
            error = "Please fill all required fields."
    else:
        error = None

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
                return redirect('manage_categories')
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
@user_passes_test(is_admin_user)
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


@user_passes_test(is_admin_user)
def add_product(request):
    categories = Category.objects.all()
    inventory = Product.objects.all().order_by('-created')
    error = None

    if request.method == 'POST':
        title = request.POST.get('title')
        sku = request.POST.get('sku')  # optional
        description = request.POST.get('description')  # <-- added
        quantity = request.POST.get('quantity')
        price = request.POST.get('price')
        category_id = request.POST.get('category')
        image = request.FILES.get('image')

        # Validate required fields
        if not (title and quantity and price and category_id):
            error = "All required fields must be filled."
            return render(request, 'admin_panel/manage_inventory.html', {
                'error': error,
                'categories': categories,
                'inventory': inventory
            })

        try:
            category = Category.objects.get(id=category_id)

            # Generate unique slug
            slug = f"{slugify(title)}-{uuid.uuid4().hex[:8]}"

            # Create product
            product = Product.objects.create(
                title=title,
                sku=sku,
                description=description,  # <-- added
                quantity=int(quantity),
                price=float(price),
                category=category,
                slug=slug,
                created_by=request.user
            )

            # Save image if uploaded
            if image:
                ProductImage.objects.create(product=product, image=image)

            return redirect('inventory')  

        except Category.DoesNotExist:
            error = "Invalid category selected."

    return render(request, 'admin_panel/manage_inventory.html', {
        'error': error,
        'categories': categories,
        'inventory': inventory
    })


# -------------------------
# sales and customer report
# -------------------------

@user_passes_test(is_admin_user)
def sales_customer_report(request):
    # Fetch all orders, newest first
    orders = Order.objects.select_related("user") \
                          .prefetch_related("orderitem_set__product") \
                          .order_by('-created_at')

    # Calculate total for each order manually
    for order in orders:
        order.total = sum(
            item.product.price * item.quantity for item in order.orderitem_set.all()
        )

    # Total sales: sum only Completed orders
    total_sales = sum(order.total for order in orders if order.status == "Completed")

    # Total orders excluding Canceled
    total_orders = orders.exclude(status="Canceled").count()

    # Customers: only those with role 'client'
    customers = CustomUser.objects.filter(role="client").annotate(
        total_orders=Count(
            "order",
            filter=Q(order__status__in=["Pending", "Completed"])
        ),
        total_spent=Sum(
            ExpressionWrapper(
                F("order__orderitem__quantity") * F("order__orderitem__product__price"),
                output_field=FloatField()
            ),
            filter=Q(order__status__in=["Pending", "Completed"])
        )
    )

    # Set totals to 0 for customers without orders
    for customer in customers:
        if customer.total_orders is None:
            customer.total_orders = 0
        if customer.total_spent is None:
            customer.total_spent = 0.0

    total_customers = customers.count()

    context = {
        "orders": orders,
        "total_sales": total_sales,
        "total_orders": total_orders,
        "customers": customers,
        "total_customers": total_customers,
    }

    return render(request, "admin_panel/sales_customer_report.html", context)


# ---------------------------
# Update item
# ---------------------------



@user_passes_test(is_admin_user)
def update_product(request, pk):
    product = get_object_or_404(Product, id=pk)
    categories = Category.objects.all()

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        sku = request.POST.get("sku", "").strip()
        description = request.POST.get("description", "").strip()
        quantity = request.POST.get("quantity")
        price = request.POST.get("price")
        category_id = request.POST.get("category")
        is_active = request.POST.get("is_active") == "on"
        images = request.FILES.getlist("images")

        # Required fields validation
        if not (title and price and quantity and category_id):
            messages.error(request, "All required fields must be filled.")
            return redirect("update_product", pk=product.id)

        try:
            category = Category.objects.get(id=category_id)

            # 🔒 SKU uniqueness check
            if sku and Product.objects.exclude(id=product.id).filter(sku=sku).exists():
                messages.error(request, f"SKU '{sku}' already exists. Please choose another.")
                return redirect("update_product", pk=product.id)

            # Update product fields
            product.title = title
            if sku:  # only update if provided
                product.sku = sku
            product.description = description
            product.quantity = int(quantity)
            product.price = float(price)
            product.category = category
            product.is_active = is_active
            product.in_stock = product.quantity > 0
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

@user_passes_test(is_admin_user)
def download_sales_report(request):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=40, bottomMargin=40, leftMargin=50, rightMargin=50)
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

    # ----------------------------------------------------------------
    # TITLE
    # ----------------------------------------------------------------
    elements.append(Paragraph("Sales & Customer Report", title_style))
    elements.append(Paragraph(f"Generated on {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}", normal))
    elements.append(Spacer(1, 12))

    # ----------------------------------------------------------------
    # CATEGORY SUMMARY
    # ----------------------------------------------------------------
    elements.append(Paragraph("Category Summary", section_title))
    categories = Category.objects.annotate(total_products=Count('products'))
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

    # ----------------------------------------------------------------
    # PRODUCT SUMMARY
    # ----------------------------------------------------------------
    elements.append(Paragraph("Product Summary", section_title))
    total_products = Product.objects.count()
    total_stock = Product.objects.aggregate(Sum('quantity'))['quantity__sum'] or 0
    total_value = Product.objects.aggregate(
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

    # ----------------------------------------------------------------
    # SALES SUMMARY
    # ----------------------------------------------------------------
    elements.append(Paragraph("Sales Summary", section_title))
    total_sales = (
        OrderItem.objects.aggregate(
            total_revenue=Sum(
                ExpressionWrapper(F('quantity') * F('product__price'), output_field=DecimalField())
            )
        )['total_revenue'] or Decimal('0.00')
    )
    total_orders = Order.objects.count()
    completed_orders = Order.objects.filter(status='completed').count()

    sales_data = [
        ["Total Orders", total_orders],
        ["Completed Orders", completed_orders],
        ["Total Sales Revenue (RWF)", f"{total_sales:.2f}"]
    ]
    sales_table = Table(sales_data, hAlign='LEFT')
    sales_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
        ('BACKGROUND', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
    ]))
    elements.append(sales_table)

    # Top Products
    elements.append(Paragraph("Top Selling Products", section_title))
    top_products = (
        OrderItem.objects.values('product__title')
        .annotate(total_sold=Sum('quantity'))
        .order_by('-total_sold')[:5]
    )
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

    # ----------------------------------------------------------------
    # CUSTOMER SUMMARY
    # ----------------------------------------------------------------
    elements.append(Paragraph("Customer Summary", section_title))
    users = CustomUser.objects.filter(is_active=True)
    total_users = users.count()
    elements.append(Paragraph(f"<b>Active Customers:</b> {total_users}", normal))

    # ----------------------------------------------------------------
    # REVENUE BY CATEGORY
    # ----------------------------------------------------------------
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

    # ----------------------------------------------------------------
    # Build PDF
    # ----------------------------------------------------------------
    doc.build(elements)
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename="sales_report.pdf")
