with open(r'c:\Users\youse\OneDrive\Desktop\v1\gui\app.py', 'r', encoding='utf-8') as f:
    text = f.read()

print("ALPRService count in gui/app.py:", text.count("ALPRService"))
print("alpr_service count in gui/app.py:", text.count("alpr_service"))
print("LPRScanner count in gui/app.py:", text.count("LPRScanner"))
print("lpr_service count in gui/app.py:", text.count("lpr_service"))
