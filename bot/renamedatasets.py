import pandas as pd

# Load CSV
df = pd.read_csv("ecommerce_faq.csv") 

# Dictionary of replacements
replacements = {
    "{{Customer Support Phone Number}}":"0786418288",
    "{{Customer Support Phone Number}}": "0786418288",
    "{{Company Website URL}}": "localhost",
    "{{Customer Support Working Hours}}": "24/7",
    "{{Customer Support}}":"Customer Support",
    "{{Order Number}}":"Order Number",
    "{{Company Website}}": "localhost on port:8000",
    "www.shopiz.com":"http://localhost on port:8000",
    "{{Track Order}}":"track order",
    "{{Product Catalog}} ":"shop by category",
    "{{Online Store}}":"more",
    "[Company Website URL]":"localhost on port:8000",
    "{{Products}}":"product",
    "{{Shop}}":"category",
    "{{Customer Support Team}}":"supporting team",
    "{{Search}}":"search",
    "{{Contact Page}}":"Contact Page",
    "{{Live Chat}}":"Live Chat",
    "{{Availability Status}}":"Availability Status",
    "{{In Stock}}":"In Stock",
    "{{Website URL}}":"http://localhost at port 8000",
    "{{Store Locator}}":"http://localhost at port:8000",
    "{{Find a Store}}":"more",
    "{{Availability}}":"Availability",
    "{{In Stock}}":"In Stock",
    "[insert website URL]":"http://localhost on port:8000",
    "[store location]":"http://localhost on port:8000",
    "{{Order History}}":"Order History",
    "{{Track My Shipment}}":"Track My Shipment",
    "{{Order Status}}":"Order Status",
    "{{Tracking Number}}":"Tracking Number",
    "{{Email Address}}":"username",
    "{{Password}}":"password",
    "{{Track Shipment}}":"Track Shipment",
    "{{Track My Order}}":"Track My Order",
    """{{Track}}"" or ""{{Submit}}""":"Track or Submit",
    "{{Find My Shipment}}":"Find My Shipment",
    "{{Shipping Confirmation Email}}":"Shipping Confirmation Email"
}

# Function to replace placeholders
def replace_placeholders(text):
    if pd.isna(text):
        return text
    for key, val in replacements.items():
        text = text.replace(key, val)
    return text

# Apply replacement to the 'response' column
df["response"] = df["response"].apply(replace_placeholders)

# Save updated CSV
df.to_csv("dataset_updated.csv", index=False)

print("Placeholders replaced successfully!")
