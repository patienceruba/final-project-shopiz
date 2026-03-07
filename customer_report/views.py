from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.conf import settings
import json
from datetime import datetime, timedelta
from store.models import Order, OrderItem, OrderTracking, Product, UserProfile
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
import io

@login_required
def order_history(request):
    """Display user's order history with filtering and pagination"""
    # Get all orders for the current user
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    
    # Get filter parameters
    status_filter = request.GET.get('status', '')
    date_filter = request.GET.get('date_filter', '')
    search_query = request.GET.get('search', '')
    
    # Apply filters
    if status_filter:
        orders = orders.filter(status=status_filter)
    
    if date_filter and date_filter != 'all':
        try:
            days = int(date_filter)
            cutoff_date = datetime.now() - timedelta(days=days)
            orders = orders.filter(created_at__gte=cutoff_date)
        except ValueError:
            pass
    
    if search_query:
        orders = orders.filter(
            Q(order_id__icontains=search_query) |
            Q(products__title__icontains=search_query)
        ).distinct()
    
    # Get order statistics
    order_stats = {
        'pending': orders.filter(status='pending').count(),
        'processing': orders.filter(status='processing').count(),
        'shipped': orders.filter(status='shipped').count(),
        'delivered': orders.filter(status='delivered').count(),
        'cancelled': orders.filter(status='cancelled').count(),
        'total': orders.count(),
    }
    
    # Calculate total spent
    total_spent = orders.filter(payment_status='completed').aggregate(
        total=Sum('total_amount')
    )['total'] or 0
    
    # Pagination
    paginator = Paginator(orders, 10)  # Show 10 orders per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'orders': page_obj,
        'order_stats': order_stats,
        'total_spent': total_spent,
        'status_filter': status_filter,
        'date_filter': date_filter,
        'search_query': search_query,
    }
    
    return render(request, 'order_history.html', context)

@login_required
def track_order(request, order_id):
    """Display detailed tracking information for a specific order"""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Get tracking history
    tracking_history = order.tracking_history.all()
    
    # Get user profile for shipping info
    try:
        user_profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        user_profile = None
    
    # Create timeline based on order status
    timeline = []
    
    # Order placed
    timeline.append({
        'status': 'Order Placed',
        'description': 'Your order has been received',
        'date': order.created_at,
        'completed': True,
        'icon': 'fas fa-shopping-cart',
        'color': 'primary'
    })
    
    # Payment status
    if order.payment_status == 'completed':
        timeline.append({
            'status': 'Payment Confirmed',
            'description': f'Payment via {order.get_payment_method_display()} confirmed',
            'date': order.created_at + timedelta(minutes=30),
            'completed': True,
            'icon': 'fas fa-check-circle',
            'color': 'success'
        })
    else:
        timeline.append({
            'status': 'Payment Pending',
            'description': 'Awaiting payment confirmation',
            'date': None,
            'completed': False,
            'icon': 'fas fa-clock',
            'color': 'warning'
        })
    
    # Processing
    if order.status in ['processing', 'shipped', 'delivered']:
        timeline.append({
            'status': 'Processing',
            'description': 'Your order is being prepared for shipment',
            'date': order.created_at + timedelta(hours=1),
            'completed': True,
            'icon': 'fas fa-cog',
            'color': 'info'
        })
    
    # Shipped
    if order.status in ['shipped', 'delivered']:
        timeline.append({
            'status': 'Shipped',
            'description': 'Your order has been dispatched' + 
                          (f' (Tracking: {order.tracking_number})' if order.tracking_number else ''),
            'date': order.created_at + timedelta(days=1),
            'completed': True,
            'icon': 'fas fa-shipping-fast',
            'color': 'primary'
        })
    
    # Delivered
    if order.status == 'delivered':
        timeline.append({
            'status': 'Delivered',
            'description': 'Your order has been delivered successfully',
            'date': order.created_at + timedelta(days=3),
            'completed': True,
            'icon': 'fas fa-check-circle',
            'color': 'success'
        })
    
    # Cancelled
    if order.status == 'cancelled':
        timeline.append({
            'status': 'Cancelled',
            'description': 'Order has been cancelled',
            'date': order.updated_at,
            'completed': True,
            'icon': 'fas fa-times-circle',
            'color': 'danger'
        })
    
    # Get order items with product details
    order_items = OrderItem.objects.filter(order=order).select_related('product')
    
    # Calculate estimated delivery
    estimated_delivery = None
    if order.status in ['processing', 'shipped']:
        estimated_delivery = order.created_at + timedelta(days=7)
    
    context = {
        'order': order,
        'tracking_history': tracking_history,
        'timeline': timeline,
        'order_items': order_items,
        'user_profile': user_profile,
        'estimated_delivery': estimated_delivery,
    }
    
    return render(request, 'track_order.html', context)

@login_required
def cancel_order(request, order_id):
    """Handle order cancellation"""
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Invalid request method'})
    
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Check if order can be cancelled
    if order.status not in ['pending', 'processing']:
        return JsonResponse({
            'success': False, 
            'message': f'Order cannot be cancelled. Current status: {order.get_status_display()}'
        })
    
    # Update order status
    order.status = 'cancelled'
    order.save()
    
    # Add tracking entry
    OrderTracking.objects.create(
        order=order,
        status='cancelled',
        description='Order cancelled by customer'
    )
    
    # Return products to stock
    order_items = OrderItem.objects.filter(order=order)
    for item in order_items:
        product = item.product
        product.quantity += item.quantity
        product.save()
    
    # If AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'message': f'Order #{order.order_id} has been cancelled successfully.',
            'order_id': order.id
        })
    
    # Regular request
    messages.success(request, f'Order #{order.order_id} has been cancelled successfully.')
    return redirect('order_history')

@login_required
def download_invoice(request, order_id):
    """Generate and download PDF invoice"""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Only allow invoice download for completed/delivered orders
    if order.status not in ['delivered', 'completed'] and order.payment_status != 'completed':
        messages.warning(request, 'Invoice is only available for paid and delivered orders.')
        return redirect('order_history')
    
    # Create PDF response
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="invoice-{order.order_id}.pdf"'
    
    # Create PDF document
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    
    # Get styles
    styles = getSampleStyleSheet()
    
    # Create content
    content = []
    
    # Title
    title = Paragraph(f"INVOICE #{order.order_id}", styles['Title'])
    content.append(title)
    content.append(Spacer(1, 20))
    
    # Order info
    order_info = f"""
    <b>Order Date:</b> {order.created_at.strftime('%B %d, %Y')}<br/>
    <b>Order Status:</b> {order.get_status_display()}<br/>
    <b>Payment Method:</b> {order.get_payment_method_display()}<br/>
    <b>Payment Status:</b> {order.get_payment_status_display()}<br/>
    """
    order_info_para = Paragraph(order_info, styles['Normal'])
    content.append(order_info_para)
    content.append(Spacer(1, 30))
    
    # Customer Info
    customer_info = f"""
    <b>Customer:</b> {order.user.get_full_name() or order.user.username}<br/>
    <b>Email:</b> {order.user.email}<br/>
    """
    
    if order.shipping_address:
        customer_info += f"<b>Shipping Address:</b><br/>{order.shipping_address}"
    
    customer_para = Paragraph(customer_info, styles['Normal'])
    content.append(customer_para)
    content.append(Spacer(1, 30))
    
    # Order Items Table
    items = OrderItem.objects.filter(order=order)
    item_data = [['Item', 'Quantity', 'Unit Price (RWF)', 'Total (RWF)']]
    
    for item in items:
        item_data.append([
            item.product.title,
            str(item.quantity),
            f"{item.price:,.2f}",
            f"{item.total_price:,.2f}"
        ])
    
    items_table = Table(item_data, colWidths=[250, 70, 100, 100])
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2563eb')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8fafc')),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ALIGN', (1, 1), (-1, -1), 'RIGHT'),
    ]))
    
    content.append(items_table)
    content.append(Spacer(1, 30))
    
    # Order Summary
    summary_data = [
        ['Subtotal:', f"RWF {order.subtotal:,.2f}"],
        ['Shipping:', f"RWF {order.shipping_cost:,.2f}"],
        ['Tax:', f"RWF {order.tax_amount:,.2f}"],
    ]
    
    if order.discount_amount > 0:
        summary_data.append(['Discount:', f"-RWF {order.discount_amount:,.2f}"])
    
    summary_data.append(['<b>Total Amount:</b>', f"<b>RWF {order.total_amount:,.2f}</b>"])
    
    summary_table = Table(summary_data, colWidths=[350, 150])
    summary_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONTNAME', (-1, -1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (-1, -1), (-1, -1), 14),
        ('TOPPADDING', (-1, -1), (-1, -1), 20),
        ('BOTTOMPADDING', (-1, -1), (-1, -1), 10),
    ]))
    
    content.append(summary_table)
    content.append(Spacer(1, 40))
    
    # Footer
    footer = Paragraph(
        "<i>Thank you for shopping with us!<br/>"
        "For any questions regarding this invoice, please contact support@shopiz.com<br/>"
        f"Invoice generated on: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}</i>",
        styles['Italic']
    )
    content.append(footer)
    
    # Build PDF
    doc.build(content)
    
    # Get PDF value from buffer
    pdf = buffer.getvalue()
    buffer.close()
    
    response.write(pdf)
    return response

@login_required
def order_details_json(request, order_id):
    """Get order details as JSON for AJAX requests"""
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        try:
            order = Order.objects.get(id=order_id, user=request.user)
            order_items = OrderItem.objects.filter(order=order).select_related('product')
            
            items_data = []
            for item in order_items:
                items_data.append({
                    'product_id': item.product.id,
                    'title': item.product.title,
                    'quantity': item.quantity,
                    'price': float(item.price),
                    'total_price': float(item.total_price),
                    'image_url': item.product.images.first().image.url if item.product.images.first() else None,
                })
            
            order_data = {
                'order_id': order.order_id,
                'status': order.get_status_display(),
                'status_code': order.status,
                'payment_status': order.get_payment_status_display(),
                'payment_method': order.get_payment_method_display(),
                'created_at': order.created_at.strftime('%B %d, %Y'),
                'subtotal': float(order.subtotal),
                'shipping_cost': float(order.shipping_cost),
                'tax_amount': float(order.tax_amount),
                'discount_amount': float(order.discount_amount),
                'total_amount': float(order.total_amount),
                'shipping_address': order.shipping_address,
                'tracking_number': order.tracking_number,
                'notes': order.notes,
                'items': items_data,
            }
            
            return JsonResponse({
                'success': True,
                'order': order_data
            })
            
        except Order.DoesNotExist:
            return JsonResponse({
                'success': False,
                'message': 'Order not found'
            })
    
    return JsonResponse({'success': False, 'message': 'Invalid request'})

@login_required
def create_order_from_cart(request):
    """Create an order from cart items"""
    if request.method == 'POST':
        try:
            cart_items = Cart.objects.filter(user=request.user)
            
            if not cart_items.exists():
                return JsonResponse({
                    'success': False,
                    'message': 'Your cart is empty'
                })
            
            # Calculate totals
            subtotal = sum(item.product.price * item.quantity for item in cart_items)
            shipping_cost = 1000  # Example flat rate
            tax_amount = subtotal * 0.18  # 18% tax example
            total_amount = subtotal + shipping_cost + tax_amount
            
            # Create order
            order = Order.objects.create(
                user=request.user,
                subtotal=subtotal,
                shipping_cost=shipping_cost,
                tax_amount=tax_amount,
                total_amount=total_amount,
                shipping_address=request.POST.get('shipping_address', ''),
                payment_method=request.POST.get('payment_method', 'momo'),
                notes=request.POST.get('notes', '')
            )
            
            # Add order items
            for cart_item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    product=cart_item.product,
                    quantity=cart_item.quantity,
                    price=cart_item.product.price
                )
                
                # Update product quantity
                product = cart_item.product
                product.quantity -= cart_item.quantity
                if product.quantity <= 0:
                    product.in_stock = False
                product.save()
            
            # Clear cart
            cart_items.delete()
            
            # Add initial tracking
            OrderTracking.objects.create(
                order=order,
                status='pending',
                description='Order created successfully'
            )
            
            return JsonResponse({
                'success': True,
                'order_id': order.id,
                'order_number': order.order_id,
                'message': 'Order created successfully!'
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'message': f'Error creating order: {str(e)}'
            })
    
    return JsonResponse({'success': False, 'message': 'Invalid request method'})