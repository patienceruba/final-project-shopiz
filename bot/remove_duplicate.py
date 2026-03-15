import pandas as pd
import re

df = pd.read_csv("dataset_updated.csv")

# remove template brackets {{ }}
df["instruction"] = df["instruction"].str.replace(r"[{}]", "", regex=True)
df["response"] = df["response"].str.replace(r"[{}]", "", regex=True)

# remove double quotes
df["instruction"] = df["instruction"].str.replace('"', '')
df["response"] = df["response"].str.replace('"', '')

# remove profanity example
bad_words = ["fucking", "fuck"]

pattern = r'\b(' + '|'.join(bad_words) + r')\b'
df["instruction"] = df["instruction"].str.replace(pattern, "", regex=True, case=False)

# normalize spaces
df["instruction"] = df["instruction"].str.replace(r"\s+", " ", regex=True).str.strip()
df["response"] = df["response"].str.replace(r"\s+", " ", regex=True).str.strip()

# remove duplicates ignoring case
df["instruction_clean"] = df["instruction"].str.lower()
df = df.drop_duplicates(subset="instruction_clean")

df = df.drop(columns=["instruction_clean"])

df.to_csv("ecommerce_faq_clean.csv", index=False)