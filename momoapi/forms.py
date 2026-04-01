from django import forms
import re

class PaymentForm(forms.Form):
    phone_number = forms.CharField(
        max_length=20,
        label="Phone Number",
        widget=forms.TextInput(attrs={
            "id": "phone_number",
            "placeholder": "07X XXX XXXX",
            "required": "required",
            "class": "form-control"
        }),
        help_text="Enter your mobile money number (e.g., 0788888888)"
    )
    
    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        label="Amount",
        widget=forms.NumberInput(attrs={
            "id": "amount",
            "readonly": "readonly",
            "class": "readonly-field"
        })
    )
    
    # Add hidden field for order_id
    order_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput()
    )
    
    def clean_phone_number(self):
        """Clean and validate phone number"""
        phone = self.cleaned_data.get('phone_number')
        
        if not phone:
            raise forms.ValidationError("Phone number is required.")
        
        # Remove spaces, dashes, and other separators
        phone = re.sub(r'[\s\-\(\)]+', '', phone.strip())
        # Remove any non-digit characters
        phone = re.sub(r'\D', '', phone)
        
        if not phone:
            raise forms.ValidationError("Please enter a valid phone number.")
        
        # Handle different formats
        # If it's a 9-digit number (e.g., 788888888)
        if len(phone) == 9:
            phone = '0' + phone
        # If it's already with country code (e.g., 250788888888)
        elif len(phone) == 12 and phone.startswith('250'):
            phone = '0' + phone[3:]
        # If it's with plus sign (e.g., +250788888888)
        elif len(phone) == 13 and phone.startswith('250'):
            phone = '0' + phone[3:]
        
        # Check if valid Rwandan format (07xxxxxxxx)
        # Rwandan phone numbers start with 07 and have 10 digits total
        if not re.match(r'^07[2-9][0-9]{7}$', phone):
            raise forms.ValidationError(
                "Enter a valid Rwandan phone number (e.g., 0788888888)"
            )
        
        # Return the formatted phone number (local format with leading 0)
        return phone
    
    def clean(self):
        """Cross-field validation"""
        cleaned_data = super().clean()
        
        # Validate that amount is positive
        amount = cleaned_data.get('amount')
        if amount is not None and amount <= 0:
            self.add_error('amount', 'Amount must be greater than zero.')
        
        return cleaned_data