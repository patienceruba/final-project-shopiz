from oletools.olevba import VBA_Parser

file_path = "database.accdb"

vbaparser = VBA_Parser(file_path)

if vbaparser.detect_vba_macros():
    for (filename, stream_path, vba_filename, vba_code) in vbaparser.extract_macros():
        print("Module:", vba_filename)
        print("-"*40)
        print(vba_code)
