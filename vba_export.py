from oletools.olevba import VBA_Parser
import os

file_path = "database.accdb"
output_folder = "vba_modules"

os.makedirs(output_folder, exist_ok=True)

vbaparser = VBA_Parser(file_path)

for (_, _, vba_filename, vba_code) in vbaparser.extract_macros():
    path = os.path.join(output_folder, vba_filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(vba_code)

print("Extraction complete")
