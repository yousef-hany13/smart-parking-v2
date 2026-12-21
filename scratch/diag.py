with open("c:/Users/youse/OneDrive/Desktop/v1/gui/app.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

with open("c:/Users/youse/OneDrive/Desktop/v1/scratch/diag_lines.txt", "w", encoding="utf-8") as f:
    for i in range(580, 750):
        if i < len(lines):
            f.write(f"{i+1}: {lines[i]}")
print("Wrote diagnostics file.")
