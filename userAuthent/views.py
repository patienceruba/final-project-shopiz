from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMessage
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.contrib.sites.shortcuts import get_current_site
from django.conf import settings
from store.models import UserProfile, Address, Order
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.http import JsonResponse, HttpResponse
from django.db.models import Sum
from django.db.models import (
    Q, Min, Max, Count, Sum, F, Avg, Prefetch,
    Case, When, IntegerField, DecimalField, Value, OuterRef, Subquery
)

User = get_user_model()


# -------------------- Registration --------------------
def register_view(request):
    if request.method == 'POST':
        first_name = request.POST.get('f-name')
        last_name = request.POST.get('l-name')
        username = request.POST.get('username')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        password = request.POST.get('password')
        password1 = request.POST.get('password1')
        profile_picture = request.FILES.get('profile_picture')

        if password != password1:
            messages.error(request, "Passwords do not match.")
            return redirect('register')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return redirect('register')

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already in use.")
            return redirect('register')

        user = User.objects.create_user(username=username, email=email, password=password)
        user.first_name = first_name
        user.last_name = last_name
        user.phone = phone
        user.is_active = False  
        user.save()
        print("done!!!")
        # Create UserProfile
        UserProfile.objects.create(user=user, profile_picture=profile_picture)

        # Send activation email
        current_site = get_current_site(request)
        mail_subject = 'Activate your Chat account.'
        message = render_to_string('auth/acc_active_email.html', {
            'user': user,
            'domain': current_site.domain,
            'uid': urlsafe_base64_encode(force_bytes(user.pk)),
            'token': default_token_generator.make_token(user),
        })

        email_message = EmailMessage(mail_subject, message, settings.DEFAULT_FROM_EMAIL, [email])
        email_message.content_subtype = 'html'
        try:
            email_message.send(fail_silently=False)
        except:
            messages.error(request, "Error sending activation email. Try again later.")
            user.delete()
            return redirect('register')

        messages.success(request, "Please confirm your email to activate your account.")
        return redirect('login')

    return render(request, 'auth/sign-up.html')


# -------------------- Login --------------------

def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        remember_me = request.POST.get("remember")

        user = authenticate(request, username=username, password=password)

        # Login success
        if user:
            if user.is_active:
                login(request, user)
                if not remember_me:
                    request.session.set_expiry(0)
                return redirect('store:home')
            else:
                messages.error(request, "Your account is not active. Check your email to activate it.")
        else:
            # Show only for login failure
            messages.error(request, "Invalid username or password. Please try again.")

    # Clear any unrelated messages before rendering
    storage = messages.get_messages(request)
    storage.used = True  # Clear old messages

    return render(request, "auth/login.html")



# -------------------- Logout --------------------
def logout_view(request):
    logout(request)
    return redirect('store:home')


# -------------------- Activation --------------------
def activate(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user and default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        return HttpResponse(f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Email Confirmed</title>
                <style>
                    body {{
                        font-family: Arial, sans-serif;
                        background-color: #f4f4f4;
                        text-align: center;
                        padding-top: 100px;
                    }}
                    .popup {{
                        background-color: #4CAF50;
                        color: white;
                        padding: 20px;
                        border-radius: 8px;
                        width: 400px;
                        margin: auto;
                        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
                        opacity: 0;
                        transform: translateY(-20px);
                        transition: all 0.5s ease;
                    }}
                    .popup.show {{
                        opacity: 1;
                        transform: translateY(0);
                    }}
                </style>
            </head>
            <body>
                <div id="popup" class="popup">
                    ✅ Email confirmed!<br>
                    Your username is <strong>{user.username}</strong>.<br>
                    You can now log in to chat.
                </div>
                <script>
                    document.addEventListener("DOMContentLoaded", function() {{
                        var popup = document.getElementById("popup");
                        setTimeout(function() {{ popup.classList.add("show"); }}, 100);
                        setTimeout(function() {{
                            popup.classList.remove("show");
                            window.location.href = '/login/';
                        }}, 5000);
                    }});
                </script>
            </body>
            </html>
        """)
    else:
        return HttpResponse('Activation link is invalid or expired.')


# -------------------- Password Reset --------------------
# def password_reset_request(request):
#     if request.method == "POST":
#         email = request.POST.get("email")
#         user = User.objects.filter(email=email).first()
#         if user:
#             subject = "Chat Password Reset"
#             context = {
#                 "email": user.email,
#                 "domain": request.get_host(),
#                 "protocol": "http",
#                 "uid": urlsafe_base64_encode(force_bytes(user.pk)),
#                 "token": default_token_generator.make_token(user),
#             }
#             message = render_to_string("auth/password_reset_email.html", context)
#             email_message = EmailMessage(subject, message, settings.DEFAULT_FROM_EMAIL, [user.email])
#             email_message.content_subtype = "html"
#             email_message.send()
#         messages.success(request, "If an account exists, a reset link has been sent.")
#         return redirect("password_reset_done")
#     return render(request, "auth/request-to-reset-password.html")

def password_reset_request(request):
    if request.method == "POST":
        email = request.POST.get("email")

        user = User.objects.filter(email=email).first()

        if not user:
            messages.error(request, "No account found with this email address.")
            return redirect("password_reset_request")

        subject = "Chat Password Reset"
        context = {
            "email": user.email,
            "domain": request.get_host(),
            "protocol": "http",
            "uid": urlsafe_base64_encode(force_bytes(user.pk)),
            "token": default_token_generator.make_token(user),
        }

        message = render_to_string("auth/password_reset_email.html", context)

        email_message = EmailMessage(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [user.email]
        )
        email_message.content_subtype = "html"
        email_message.send()

        messages.success(request, "Password reset link sent to your email.")
        return redirect("password_reset_done")

    return render(request, "auth/request-to-reset-password.html")

def password_reset_confirm(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except:
        user = None

    if user and default_token_generator.check_token(user, token):
        if request.method == "POST":
            password = request.POST.get("password")
            password1 = request.POST.get("password1")
            if password == password1:
                user.set_password(password)
                user.save()
                messages.success(request, "Password reset successfully.")
                return redirect("login")
            else:
                messages.error(request, "Passwords do not match.")
        return render(request, "auth/password_reset_confirm.html")
    else:
        messages.error(request, "Reset link invalid or expired.")
        return redirect("password_reset_request")


def password_reset_done(request):
    return render(request, "auth/password_reset_done.html")






# @login_required
# def edit_profile(request):
#     # Only the logged-in user’s data
#     user = request.user
#     profile, _ = UserProfile.objects.get_or_create(user=user)

#     if request.method == 'POST':
#         # Fetch form data
#         first_name = request.POST.get('first_name', '').strip()
#         last_name = request.POST.get('last_name', '').strip()
#         email = request.POST.get('email', '').strip()
#         phone = request.POST.get('phone', '').strip()
#         profile_picture = request.FILES.get('profile_picture')

#         # Update Django's built-in user model
#         user.first_name = first_name
#         user.last_name = last_name
#         user.email = email
#         user.save()

#         # Update linked UserProfile model
#         profile.phone = phone
#         if profile_picture:
#             profile.profile_picture = profile_picture
#             print("profile picture has been edited")
#         profile.save()

#         messages.success(request, 'Your profile has been updated successfully.')
#         return redirect('edit_profile')

#     context = {
#         'user': user,
#         'profile': profile,
#     }
#     return render(request, 'userAuthent/edit_profile.html', context)

# @login_required
# def edit_profile(request):
#     # Only the logged-in user's data
#     user = request.user
#     profile, _ = UserProfile.objects.get_or_create(user=user)

#     if request.method == 'POST':
#         # Check if this is an AJAX request
#         is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        
#         # Fetch form data
#         first_name = request.POST.get('first_name', '').strip()
#         last_name = request.POST.get('last_name', '').strip()
#         email = request.POST.get('email', '').strip()
#         phone = request.POST.get('phone', '').strip()
#         profile_picture = request.FILES.get('profile_picture')
#         remove_picture = request.POST.get('remove_picture') == 'true'

#         # Update Django's built-in user model
#         user.first_name = first_name
#         user.last_name = last_name
#         user.email = email
#         user.save()

#         # Update linked UserProfile model
#         profile.phone = phone
        
#         # Handle profile picture removal
#         if remove_picture:
#             if profile.profile_picture:
#                 profile.profile_picture.delete(save=False)
#                 profile.profile_picture = None
#                 print("Profile picture removed")
        
#         # Handle new profile picture upload
#         if profile_picture:
#             # Validate file size (5MB max)
#             if profile_picture.size > 5 * 1024 * 1024:
#                 if is_ajax:
#                     return JsonResponse({
#                         'success': False,
#                         'error': 'File size must be less than 5MB'
#                     })
#                 messages.error(request, 'File size must be less than 5MB')
#                 return redirect('edit_profile')
            
#             # Validate file type
#             allowed_types = ['image/jpeg', 'image/png', 'image/gif', 'image/jpg']
#             if profile_picture.content_type not in allowed_types:
#                 if is_ajax:
#                     return JsonResponse({
#                         'success': False,
#                         'error': 'Please upload a valid image file (JPG, PNG, GIF)'
#                     })
#                 messages.error(request, 'Please upload a valid image file (JPG, PNG, GIF)')
#                 return redirect('edit_profile')
            
#             # Delete old picture if it exists
#             if profile.profile_picture:
#                 profile.profile_picture.delete(save=False)
            
#             # Save new picture
#             profile.profile_picture = profile_picture
#             print("Profile picture uploaded successfully")
        
#         profile.save()
        
#         # Handle AJAX response
#         if is_ajax:
#             return JsonResponse({
#                 'success': True,
#                 'message': 'Your profile has been updated successfully.',
#                 'profile_picture_url': profile.profile_picture.url if profile.profile_picture else None
#             })
        
#         # Handle regular form submission
#         messages.success(request, 'Your profile has been updated successfully.')
#         return redirect('edit_profile')

#     # Handle AJAX GET requests (for fetching address data, etc.)
#     if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
#         return JsonResponse({
#             'success': True,
#             'user': {
#                 'first_name': user.first_name,
#                 'last_name': user.last_name,
#                 'email': user.email,
#                 'username': user.username,
#             },
#             'profile': {
#                 'phone': profile.phone,
#                 'profile_picture_url': profile.profile_picture.url if profile.profile_picture else None
#             }
#         })

#     context = {
#         'user': user,
#         'profile': profile,
#     }
#     return render(request, 'userAuthent/edit_profile.html', context)



from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
# from .models import UserProfile
import json

# @login_required
# def edit_profile(request):
#     # Only the logged-in user's data
#     user = request.user
#     profile, _ = UserProfile.objects.get_or_create(user=user)
#     addresses = Address.objects.filter(user=user)
#     if request.method == 'POST':
#         # Check if this is an AJAX request
#         is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        
#         # Fetch form data
#         first_name = request.POST.get('first_name', '').strip()
#         last_name = request.POST.get('last_name', '').strip()
#         email = request.POST.get('email', '').strip()
#         phone = request.POST.get('phone', '').strip()
#         profile_picture = request.FILES.get('profile_picture')
#         remove_picture = request.POST.get('remove_picture') == 'true'

#         # Update Django's built-in user model
#         user.first_name = first_name
#         user.last_name = last_name
#         user.email = email
#         user.save()

#         # Update linked UserProfile model
#         profile.phone = phone
        
#         # Handle profile picture removal
#         if remove_picture:
#             if profile.profile_picture:
#                 profile.profile_picture.delete(save=False)
#                 profile.profile_picture = None
#                 print("Profile picture removed")
        
#         # Handle new profile picture upload
#         if profile_picture:
#             # Validate file size (5MB max)
#             if profile_picture.size > 5 * 1024 * 1024:
#                 if is_ajax:
#                     return JsonResponse({
#                         'success': False,
#                         'error': 'File size must be less than 5MB'
#                     })
#                 messages.error(request, 'File size must be less than 5MB')
#                 return redirect('edit_profile')
            
#             # Validate file type
#             allowed_types = ['image/jpeg', 'image/png', 'image/gif', 'image/jpg']
#             if profile_picture.content_type not in allowed_types:
#                 if is_ajax:
#                     return JsonResponse({
#                         'success': False,
#                         'error': 'Please upload a valid image file (JPG, PNG, GIF)'
#                     })
#                 messages.error(request, 'Please upload a valid image file (JPG, PNG, GIF)')
#                 return redirect('edit_profile')
            
#             # Delete old picture if it exists
#             if profile.profile_picture:
#                 profile.profile_picture.delete(save=False)
            
#             # Save new picture
#             profile.profile_picture = profile_picture
#             print(f"Profile picture uploaded: {profile_picture.name}")
        
#         profile.save()
        
#         # Handle AJAX response
#         if is_ajax:
#             return JsonResponse({
#                 'success': True,
#                 'message': 'Your profile has been updated successfully.',
#                 'profile_picture_url': profile.profile_picture.url if profile.profile_picture else None,
#                 'user_data': {
#                     'first_name': user.first_name,
#                     'last_name': user.last_name,
#                     'email': user.email,
#                     'phone': profile.phone
#                 }
#             })
        
#         # Handle regular form submission
#         messages.success(request, 'Your profile has been updated successfully.')
#         return redirect('edit_profile')

#     # Handle AJAX GET requests (for fetching address data, etc.)
#     if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
#         return JsonResponse({
#             'success': True,
#             'user': {
#                 'first_name': user.first_name,
#                 'last_name': user.last_name,
#                 'email': user.email,
#                 'username': user.username,
#             },
#             'profile': {
#                 'phone': profile.phone,
#                 'profile_picture_url': profile.profile_picture.url if profile.profile_picture else None
#             }
#         })

#     # Get addresses and other data for the template
#     try:
#         from store.models import Address, Order
#         addresses = Address.objects.filter(user=user)
#         order_count = Order.objects.filter(user=user).count()
#         total_spent = Order.objects.filter(user=user, status='completed').aggregate(total=models.Sum('total'))['total'] or 0
#     except:
#         addresses = []
#         order_count = 0
#         total_spent = 0

#     context = {
#         'user': user,
#         'addresses': addresses,
#         'profile': profile,
#         'addresses': addresses,
#         'order_count': order_count,
#         'total_spent': total_spent,
#     }
#     return render(request, 'userAuthent/edit_profile.html', context)


@login_required
def edit_profile(request):
    user = request.user
    profile, _ = UserProfile.objects.get_or_create(user=user)

    if request.method == 'POST':
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

        # Form data
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        profile_picture = request.FILES.get('profile_picture')
        remove_picture = request.POST.get('remove_picture') == 'true'

        # Update user
        user.first_name = first_name
        user.last_name = last_name
        user.email = email
        user.save()

        # Update profile
        profile.phone = phone

        # Remove picture
        if remove_picture and profile.profile_picture:
            profile.profile_picture.delete(save=False)
            profile.profile_picture = None

        # Upload new picture
        if profile_picture:
            if profile_picture.size > 5 * 1024 * 1024:
                if is_ajax:
                    return JsonResponse({
                        'success': False,
                        'error': 'File size must be less than 5MB'
                    })
                messages.error(request, 'File size must be less than 5MB')
                return redirect('edit_profile')

            allowed_types = ['image/jpeg', 'image/png', 'image/gif', 'image/jpg']
            if profile_picture.content_type not in allowed_types:
                if is_ajax:
                    return JsonResponse({
                        'success': False,
                        'error': 'Invalid image format'
                    })
                messages.error(request, 'Invalid image format')
                return redirect('edit_profile')

            if profile.profile_picture:
                profile.profile_picture.delete(save=False)

            profile.profile_picture = profile_picture

        profile.save()

        if is_ajax:
            return JsonResponse({
                'success': True,
                'message': 'Profile updated successfully',
                'profile_picture_url': profile.profile_picture.url if profile.profile_picture else None,
                'user_data': {
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'email': user.email,
                    'phone': profile.phone
                }
            })

        messages.success(request, 'Your profile has been updated successfully.')
        return redirect('edit_profile')

    # AJAX GET
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'user': {
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
                'username': user.username,
            },
            'profile': {
                'phone': profile.phone,
                'profile_picture_url': profile.profile_picture.url if profile.profile_picture else None
            }
        })

    # Normal page load
    addresses = Address.objects.filter(user=user)

    order_stats = Order.objects.filter(user=user).aggregate(
        total_orders=Count('id'),
        total_spent=Sum('total_amount'),
        pending_orders=Count('id', filter=Q(status='pending')),
        completed_orders=Count('id', filter=Q(status='delivered'))
    )

    # Fallback to 0 if None
    order_count = order_stats['total_orders'] or 0
    total_spent = order_stats['total_spent'] or 0

    context = {
        'user': user,
        'profile': profile,
        'addresses': addresses,
        'order_count': order_count,
        'total_spent': total_spent,
    }

    return render(request, 'userAuthent/edit_profile.html', context)