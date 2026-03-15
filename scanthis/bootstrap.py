import sys
import subprocess
import importlib.util
import os
import platform

REQUIRED_PACKAGES = [
    "rich>=10.0.0",
    "watchdog>=2.0.0"
]

def is_installed(package_name):
    # Remove version constraints for simple check
    base_name = package_name.split(">")[0].split("=")[0].strip()
    return importlib.util.find_spec(base_name) is not None

def install_dependencies():
    print("Repairing dependencies...")
    for package in REQUIRED_PACKAGES:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
            print(f"  [OK] Installed {package}")
        except Exception as e:
            print(f"  [ERROR] Failed to install {package}: {e}")

def bootstrap():
    """Automatic check, install, and migration for CLI use."""
    # 1. Migration check
    if os.path.exists(".codemap") and not os.path.exists(".scanthis"):
        print("[MIGRATION] Moving .codemap to .scanthis...")
        try:
            os.rename(".codemap", ".scanthis")
        except Exception as e:
            print(f"  [ERROR] Failed to migrate .codemap: {e}")
            
    if os.path.exists(".codemapignore") and not os.path.exists(".scanthisignore"):
        print("[MIGRATION] Renaming .codemapignore to .scanthisignore...")
        try:
            os.rename(".codemapignore", ".scanthisignore")
        except Exception as e:
            print(f"  [ERROR] Failed to migrate .codemapignore: {e}")

    # 2. Dependency check
    missing = [p for p in REQUIRED_PACKAGES if not is_installed(p)]
    if missing:
        print(f"Missing optional dependencies: {', '.join(missing)}")
        try:
            # Silently try to install
            subprocess.check_call([sys.executable, "-m", "pip", "install", *missing], 
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except:
            print("Failed to auto-bootstrap. Some features may be disabled.")
            return False
    return True

def doctor():
    """Environment diagnostic report."""
    results = []
    
    # Python info
    results.append(f"Python: {sys.version.split()[0]} ({platform.system()})")
    results.append(f"Executable: {sys.executable}")
    
    # Packages
    for p in REQUIRED_PACKAGES:
        status = "INSTALLED" if is_installed(p) else "MISSING"
        results.append(f"Package {p:15} {status}")
        
    # Context
    results.append(f"CWD: {os.getcwd()}")
    writable = "OK" if os.access(".", os.W_OK) else "LOCKED"
    results.append(f"Workspace Writable: {writable}")
    
    # Config
    ignore_file = os.path.join(".", ".scanthisignore")
    results.append(f"Ignore Config (.scanthisignore): {'EXISTS' if os.path.exists(ignore_file) else 'NONE'}")
    
    tuning_file = os.path.join(".scanthis", "tuning.json")
    results.append(f"Tuning Overlay (tuning.json): {'EXISTS' if os.path.exists(tuning_file) else 'NONE'}")
    
    # Analysis Registry (Internal health check)
    from scanthis.cli import main
    results.append(f"CLI Command Registry: OK")
    
    return results
