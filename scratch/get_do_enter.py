with open(r'c:\Users\youse\OneDrive\Desktop\v1\gui\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

with open(r'c:\Users\youse\OneDrive\Desktop\v1\scratch\do_enter.py', 'w', encoding='utf-8') as out:
    for idx in range(941, 1070):
        out.write(f"{idx+1}: {lines[idx]}")
