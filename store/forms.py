from django import forms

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