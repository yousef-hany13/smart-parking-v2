import sys
import os

sys.path.append(r'c:\Users\youse\OneDrive\Desktop\v1')

try:
    print("Compiling services/lpr_service.py...")
    import services.lpr_service
    print("  Success!")

    print("Compiling services/alpr_service.py...")
    import services.alpr_service
    print("  Success!")

    print("Compiling api_server.py...")
    # api_server starts flask and runs loop if main, but importing it is fine
    import api_server
    print("  Success!")

    print("Checking syntax of gui/app.py...")
    # gui/app requires tkinter and complex imports but we can compile it with py_compile
    import py_compile
    py_compile.compile(r'c:\Users\youse\OneDrive\Desktop\v1\gui\app.py')
    print("  Success!")

    print("\nAll files compiled without syntax errors!")
except Exception as e:
    print(f"Compilation error: {e}")
    sys.exit(1)
