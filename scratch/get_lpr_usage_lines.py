with open(r'c:\Users\youse\OneDrive\Desktop\v1\gui\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

with open(r'c:\Users\youse\OneDrive\Desktop\v1\scratch\lpr_usage_lines.txt', 'w', encoding='utf-8') as out:
    for i, line in enumerate(lines):
        if 'ALPRService' in line or 'LPRScanner' in line or 'lpr_service' in line or 'alpr_service' in line:
            out.write(f"Line {i+1}: {line.strip()}\n")
            for j in range(max(0, i-2), min(len(lines), i+8)):
                out.write(f"  {j+1}: {lines[j].rstrip()}\n")
            out.write("-" * 50 + "\n")
