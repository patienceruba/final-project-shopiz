from django import forms
from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import get_user_model
from django.core.validators import RegexValidator, MinValueValidator, MaxValueValidator
from .models import ProductReview, Address, UserProfile, Order
import re

User = get_user_model()

# ==================== USER AUTHENTICATION FORMS ====================

class CustomUserCreationForm(UserCreationForm):
    """Enhanced user registration form"""
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your email',
            'autocomplete': 'email'
        })
    )
    
    phone = forms.CharField(
        required=True,
        validators=[
            RegexValidator(
                regex=r'^\+?[0-9]{10,15}$',
                message="Phone number must be entered in format: '+250788888888'. Up to 15 digits allowed."
            )
        ],
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter phone number (e.g., 0788888888)'
        })
    )
    
    first_name = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your first name'
        })
    )
    
    last_name = forms.CharField(
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your last name'
        })
    )
    
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter password',
            'autocomplete': 'new-password'
        })
    )
    
    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirm password',
            'autocomplete': 'new-password'
        })
    )
    
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if field_name not in ['phone']:
                field.widget.attrs.update({'class': 'form-control'})
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email
    
    def clean_phone(self):
        phone = self.cleaned_data.get('phone')
        # Remove any non-digit characters
        phone = re.sub(r'\D', '', phone)
        if UserProfile.objects.filter(phone=phone).exists():
            raise forms.ValidationError("This phone number is already registered.")
        return phone

class CustomLoginForm(AuthenticationForm):
    """Enhanced login form"""
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Username or Email',
            'autocomplete': 'username'
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password',
            'autocomplete': 'current-password'
        })
    )
    remember_me = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

# ==================== PRODUCT REVIEW FORMS ====================

class ReviewForm(forms.ModelForm):
    """Form for product reviews"""
    RATING_CHOICES = [
        (5, '★★★★★ (Excellent)'),
        (4, '★★★★☆ (Very Good)'),
        (3, '★★★☆☆ (Average)'),
        (2, '★★☆☆☆ (Poor)'),
        (1, '★☆☆☆☆ (Terrible)'),
    ]
    
    rating = forms.ChoiceField(
        choices=RATING_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'rating-radio'}),
        initial=5
    )
    
    title = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Summary of your review (e.g., "Great product!", "Could be better...")'
        })
    )
    
    review = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 5,
            'placeholder': 'Write your detailed review here... Share your experience with this product.'
        })
    )
    
    pros = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 2,
            'placeholder': 'What did you like about this product? (Optional)'
        })
    )
    
    cons = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 2,
            'placeholder': 'What could be improved? (Optional)'
        })
    )
    
    class Meta:
        model = ProductReview
        fields = ['rating', 'title', 'review', 'pros', 'cons']
    
    def clean_review(self):
        review = self.cleaned_data.get('review')
        if len(review) < 10:
            raise forms.ValidationError("Review must be at least 10 characters long.")
        return review

# ==================== ADDRESS FORMS ====================

# class AddressForm(forms.ModelForm):
#     """Form for shipping/billing addresses"""
#     COUNTRY_CHOICES = [
#         ('RW', 'Rwanda'),
#         ('UG', 'Uganda'),
#         ('KE', 'Kenya'),
#         ('TZ', 'Tanzania'),
#         ('BI', 'Burundi'),
#         ('CD', 'DR Congo'),
#     ]
    
#     address_type = forms.ChoiceField(
#         choices=Address.ADDRESS_TYPE_CHOICES,
#         widget=forms.RadioSelect(attrs={'class': 'address-type-radio'}),
#         initial='both'
#     )
    
#     full_name = forms.CharField(
#         max_length=100,
#         widget=forms.TextInput(attrs={
#             'class': 'form-control',
#             'placeholder': 'Full name (e.g., John Doe)'
#         })
#     )
    
#     phone_number = forms.CharField(
#         max_length=15,
#         validators=[
#             RegexValidator(
#                 regex=r'^\+?[0-9]{10,15}$',
#                 message="Enter a valid phone number"
#             )
#         ],
#         widget=forms.TextInput(attrs={
#             'class': 'form-control',
#             'placeholder': 'Phone number (e.g., 0788888888)'
#         })
#     )
    
#     address_line1 = forms.CharField(
#         max_length=255,
#         widget=forms.TextInput(attrs={
#             'class': 'form-control',
#             'placeholder': 'Street address, P.O. Box'
#         })
#     )
    
#     address_line2 = forms.CharField(
#         required=False,
#         max_length=255,
#         widget=forms.TextInput(attrs={
#             'class': 'form-control',
#             'placeholder': 'Apartment, suite, unit, building (optional)'
#         })
#     )
    
#     city = forms.CharField(
#         max_length=100,
#         widget=forms.TextInput(attrs={
#             'class': 'form-control',
#             'placeholder': 'City (e.g., Kigali)'
#         })
#     )
    
#     state = forms.CharField(
#         max_length=100,
#         required=False,
#         widget=forms.TextInput(attrs={
#             'class': 'form-control',
#             'placeholder': 'State/Province (optional)'
#         })
#     )
    
#     postal_code = forms.CharField(
#         max_length=20,
#         required=False,
#         widget=forms.TextInput(attrs={
#             'class': 'form-control',
#             'placeholder': 'Postal code (optional)'
#         })
#     )
    
#     country = forms.ChoiceField(
#         choices=COUNTRY_CHOICES,
#         widget=forms.Select(attrs={'class': 'form-control'})
#     )
    
#     delivery_instructions = forms.CharField(
#         required=False,
#         widget=forms.Textarea(attrs={
#             'class': 'form-control',
#             'rows': 3,
#             'placeholder': 'Special delivery instructions (e.g., gate code, landmark)'
#         })
#     )
    
#     is_default = forms.BooleanField(
#         required=False,
#         initial=False,
#         widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
#     )
    
#     class Meta:
#         model = Address
#         fields = [
#             'address_type', 'full_name', 'phone_number', 'address_line1',
#             'address_line2', 'city', 'state', 'postal_code', 'country',
#             'delivery_instructions', 'is_default'
#         ]
    
#     def clean_phone_number(self):
#         phone = self.cleaned_data.get('phone_number')
#         # Remove any non-digit characters
#         phone = re.sub(r'\D', '', phone)
#         return phone
import re
from django import forms
from django.core.validators import RegexValidator
from .models import Address

class AddressForm(forms.ModelForm):
    """Form for shipping/billing addresses"""
    
    # Use the actual country names, not codes
    COUNTRY_CHOICES = [
        ('Rwanda', 'Rwanda'),
        ('Uganda', 'Uganda'),
        ('Kenya', 'Kenya'),
        ('Tanzania', 'Tanzania'),
        ('Burundi', 'Burundi'),
        ('DR Congo', 'DR Congo'),
    ]
    
    address_type = forms.ChoiceField(
        choices=Address.ADDRESS_TYPE_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'address-type-radio'}),
        initial='both'
    )
    
    full_name = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Full name (e.g., John Doe)',
            'required': 'required'
        })
    )
    
    phone_number = forms.CharField(
        max_length=15,
        required=True,
        validators=[
            RegexValidator(
                regex=r'^\+?[0-9]{10,15}$',
                message="Enter a valid phone number (10-15 digits)"
            )
        ],
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Phone number (e.g., 0788888888)',
            'required': 'required'
        })
    )
    
    address_line1 = forms.CharField(
        max_length=255,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Street address, P.O. Box',
            'required': 'required'
        })
    )
    
    address_line2 = forms.CharField(
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Apartment, suite, unit, building (optional)'
        })
    )
    
    city = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'City (e.g., Kigali)',
            'required': 'required'
        })
    )
    
    state = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'State/Province (optional)'
        })
    )
    
    postal_code = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Postal code (optional)'
        })
    )
    
    country = forms.ChoiceField(
        choices=COUNTRY_CHOICES,
        required=True,
        widget=forms.Select(attrs={'class': 'form-control', 'required': 'required'})
    )
    
    delivery_instructions = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Special delivery instructions (e.g., gate code, landmark)'
        })
    )
    
    is_default = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    class Meta:
        model = Address
        fields = [
            'address_type', 'full_name', 'phone_number', 'address_line1',
            'address_line2', 'city', 'state', 'postal_code', 'country',
            'delivery_instructions', 'is_default'
        ]
    
    def clean_phone_number(self):
        phone = self.cleaned_data.get('phone_number')
        if phone:
            # Remove any non-digit characters
            phone = re.sub(r'\D', '', phone)
            if len(phone) < 10 or len(phone) > 15:
                raise forms.ValidationError('Phone number must be between 10 and 15 digits')
        return phone
    
    def clean(self):
        cleaned_data = super().clean()
        # If state is empty, set it to city for model compatibility
        if not cleaned_data.get('state'):
            cleaned_data['state'] = cleaned_data.get('city', '')
        return cleaned_data
# ==================== PAYMENT FORMS ====================

# forms.py - Updated PaymentForm

class PaymentForm(forms.Form):
    """Form for payment information with proper phone number handling"""
    
    # Payment method choices
    PAYMENT_METHOD_CHOICES = [
        ('momo', 'Mobile Money (MTN, Airtel, Tigo)'),
        ('card', 'Credit/Debit Card'),
        ('cash', 'Cash on Delivery'),
    ]
    
    payment_method = forms.ChoiceField(
        choices=PAYMENT_METHOD_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'payment-method-radio'}),
        initial='momo',
        required=True
    )
    
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        label="Phone Number",
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '07X XXX XXXX',
            'id': 'payment_phone_number',
            'autocomplete': 'tel'
        }),
        validators=[
            RegexValidator(
                regex=r'^[0-9]{10,12}$',
                message="Enter a valid phone number (10-12 digits)"
            )
        ]
    )
    
    # Optional card fields
    card_number = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'XXXX XXXX XXXX XXXX',
            'autocomplete': 'cc-number'
        })
    )
    
    card_expiry = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'MM/YY',
            'autocomplete': 'cc-exp'
        })
    )
    
    card_cvv = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'CVV',
            'autocomplete': 'cc-csc',
            'maxlength': '4'
        })
    )
    
    card_name = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Name on card',
            'autocomplete': 'cc-name'
        })
    )
    
    order_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput()
    )
    
    def clean_phone_number(self):
        """Clean and validate phone number"""
        payment_method = self.cleaned_data.get('payment_method')
        phone_number = self.cleaned_data.get('phone_number')
        
        # If payment method is mobile money, phone number is required
        if payment_method == 'momo':
            if not phone_number:
                raise forms.ValidationError("Phone number is required for mobile money payment.")
            
            # Clean phone number - remove spaces and special characters
            phone_number = re.sub(r'\s+', '', phone_number.strip())
            phone_number = re.sub(r'[^0-9]', '', phone_number)
            
            # Validate Rwandan phone number format
            if len(phone_number) == 9:
                phone_number = '0' + phone_number
            elif len(phone_number) == 12 and phone_number.startswith('250'):
                phone_number = '0' + phone_number[3:]
            elif len(phone_number) == 13 and phone_number.startswith('+250'):
                phone_number = '0' + phone_number[4:]
            
            # Check if it's a valid Rwandan phone number
            if not re.match(r'^07[2-9][0-9]{7}$', phone_number):
                raise forms.ValidationError(
                    "Enter a valid Rwandan phone number (e.g., 0788888888 or 250788888888)"
                )
            
            return phone_number
        
        return phone_number or ''
    
    def clean(self):
        """Cross-field validation"""
        cleaned_data = super().clean()
        payment_method = cleaned_data.get('payment_method')
        
        # Validate card details if card payment is selected
        if payment_method == 'card':
            card_number = cleaned_data.get('card_number')
            card_expiry = cleaned_data.get('card_expiry')
            card_cvv = cleaned_data.get('card_cvv')
            card_name = cleaned_data.get('card_name')
            
            if not card_number:
                self.add_error('card_number', 'Card number is required.')
            elif not re.match(r'^[0-9]{15,16}$', re.sub(r'\s', '', card_number)):
                self.add_error('card_number', 'Invalid card number format.')
            
            if not card_expiry:
                self.add_error('card_expiry', 'Expiry date is required.')
            elif not re.match(r'^(0[1-9]|1[0-2])\/([0-9]{2})$', card_expiry):
                self.add_error('card_expiry', 'Invalid expiry date format. Use MM/YY.')
            
            if not card_cvv:
                self.add_error('card_cvv', 'CVV is required.')
            elif not re.match(r'^[0-9]{3,4}$', card_cvv):
                self.add_error('card_cvv', 'Invalid CVV format.')
            
            if not card_name:
                self.add_error('card_name', 'Name on card is required.')
        
        return cleaned_data

# ==================== CHECKOUT FORMS ====================

class CheckoutForm(forms.Form):
    """Combined checkout form"""
    shipping_same_as_billing = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    create_account = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        label="Create an account for faster checkout"
    )
    
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Email address (for order updates)'
        })
    )
    
    password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password (if creating account)'
        })
    )
    
    def clean(self):
        cleaned_data = super().clean()
        create_account = cleaned_data.get('create_account')
        
        if create_account:
            email = cleaned_data.get('email')
            password = cleaned_data.get('password')
            
            if not email:
                raise forms.ValidationError("Email is required to create an account.")
            
            if not password:
                raise forms.ValidationError("Password is required to create an account.")
        
        return cleaned_data

# ==================== PROMO CODE FORM ====================

class PromoCodeForm(forms.Form):
    """Form for applying promo codes"""
    promo_code = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter promo code',
            'autocomplete': 'off'
        })
    )
    
    def clean_promo_code(self):
        code = self.cleaned_data.get('promo_code', '').strip().upper()
        if not code:
            raise forms.ValidationError("Please enter a promo code.")
        return code

# ==================== CONTACT FORM ====================

class ContactForm(forms.Form):
    """Contact form for customer support"""
    name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Your full name'
        })
    )
    
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Your email address'
        })
    )
    
    phone = forms.CharField(
        required=False,
        max_length=15,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Your phone number (optional)'
        })
    )
    
    subject = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Subject'
        })
    )
    
    message = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 5,
            'placeholder': 'How can we help you?'
        })
    )
    
    order_number = forms.CharField(
        required=False,
        max_length=20,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Order number (if applicable)'
        })
    )

# ==================== NEWSLETTER FORM ====================

class NewsletterForm(forms.Form):
    """Newsletter subscription form"""
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your email',
            'aria-label': 'Email for newsletter'
        })
    )
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        # You could add validation to check if already subscribed
        return email

# ==================== SEARCH FORM ====================

class SearchForm(forms.Form):
    """Product search form"""
    q = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search products...',
            'aria-label': 'Search'
        })
    )
    
    category = forms.ChoiceField(
        required=False,
        choices=[('', 'All Categories')],
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    min_price = forms.DecimalField(
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Min price'
        })
    )
    
    max_price = forms.DecimalField(
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Max price'
        })
    )
    
    sort = forms.ChoiceField(
        required=False,
        choices=[
            ('newest', 'Newest'),
            ('price_low', 'Price: Low to High'),
            ('price_high', 'Price: High to Low'),
            ('name_asc', 'Name: A to Z'),
            ('name_desc', 'Name: Z to A'),
            ('popular', 'Most Popular'),
            ('rated', 'Top Rated'),
        ],
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    in_stock = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    on_sale = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    
    def __init__(self, *args, **kwargs):
        categories = kwargs.pop('categories', [])
        super().__init__(*args, **kwargs)
        
        # Update category choices
        if categories:
            self.fields['category'].choices += [(c.id, c.name) for c in categories]
    
    def clean(self):
        cleaned_data = super().clean()
        min_price = cleaned_data.get('min_price')
        max_price = cleaned_data.get('max_price')
        
        if min_price and max_price and min_price > max_price:
            raise forms.ValidationError("Minimum price cannot be greater than maximum price.")
        
        return cleaned_data

# ==================== PROFILE FORMS ====================

class UserProfileForm(forms.ModelForm):
    """Form for editing user profile"""
    first_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    
    last_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    
    email = forms.EmailField(
        required=False,
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    
    class Meta:
        model = UserProfile
        fields = ['phone', 'profile_picture', 'date_of_birth', 
                 'newsletter_subscription', 'email_notifications', 
                 'sms_notifications', 'price_drop_alerts', 'back_in_stock_alerts']
        widgets = {
            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Phone number'
            }),
            'date_of_birth': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'profile_picture': forms.FileInput(attrs={
                'class': 'form-control-file'
            }),
            'newsletter_subscription': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'email_notifications': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'sms_notifications': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'price_drop_alerts': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'back_in_stock_alerts': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            self.fields['first_name'].initial = self.user.first_name
            self.fields['last_name'].initial = self.user.last_name
            self.fields['email'].initial = self.user.email
    
    def save(self, commit=True):
        profile = super().save(commit=False)
        
        if self.user:
            self.user.first_name = self.cleaned_data.get('first_name', '')
            self.user.last_name = self.cleaned_data.get('last_name', '')
            self.user.email = self.cleaned_data.get('email', '')
            if commit:
                self.user.save()
        
        if commit:
            profile.save()
        
        return profile

# ==================== PASSWORD CHANGE FORM ====================

class CustomPasswordChangeForm(forms.Form):
    """Custom password change form"""
    current_password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Current password'
        })
    )
    
    new_password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'New password'
        })
    )
    
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirm new password'
        })
    )
    
    def clean(self):
        cleaned_data = super().clean()
        new_password = cleaned_data.get('new_password')
        confirm_password = cleaned_data.get('confirm_password')
        
        if new_password and confirm_password and new_password != confirm_password:
            raise forms.ValidationError("Passwords do not match.")
        
        # Add password strength validation
        if new_password and len(new_password) < 8:
            raise forms.ValidationError("Password must be at least 8 characters long.")
        
        return cleaned_data

# ==================== ORDER CANCELLATION FORM ====================

class OrderCancellationForm(forms.Form):
    """Form for cancelling orders with reason"""
    REASON_CHOICES = [
        ('changed_mind', 'Changed my mind'),
        ('found_cheaper', 'Found cheaper elsewhere'),
        ('delayed_shipping', 'Shipping too slow'),
        ('wrong_item', 'Ordered wrong item'),
        ('payment_issues', 'Payment issues'),
        ('other', 'Other reason'),
    ]
    
    reason = forms.ChoiceField(
        choices=REASON_CHOICES,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    details = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Please provide more details (optional)'
        })
    )
    
    confirm = forms.BooleanField(
        required=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        label="I understand that cancelling this order cannot be undone"
    )
class PaymentForm(forms.Form):
    phone_number = forms.CharField(
        max_length=20,
        label="Phone Number",
        widget=forms.TextInput(attrs={
            # "id": "phone_number",
            "placeholder": "07X XXX XXXX",
            "required": "required"
        })
    )
    # amount = forms.DecimalField(
    #     max_digits=10,
    #     decimal_places=2,
    #     label="Amount",
    #     widget=forms.NumberInput(attrs={
    #         "id": "amount",
    #         "readonly": "readonly",
    #         "class": "readonly-field"
    #     })
    # )
    
    # Add hidden field for order_id
    order_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput()
    )