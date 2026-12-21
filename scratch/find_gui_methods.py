with open(r'c:\Users\youse\OneDrive\Desktop\v1\gui\app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

with open(r'c:\Users\youse\OneDrive\Desktop\v1\scratch\gui_methods.txt', 'w', encoding='utf-8') as out:
    for i, line in enumerate(lines):
        if 'def do_enter' in line or 'def do_exit' in line or 'def update_lpr_activity' in line:
            out.write(f"Line {i+1}: {line.strip()}\n")
            for j in range(max(0, i-5), min(len(lines), i+30)):
                out.write(f"  {j+1}: {lines[j].rstrip()}\n")
            out.write("-" * 50 + "\n")
