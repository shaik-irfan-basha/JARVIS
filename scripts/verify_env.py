
import sys
import importlib.util
import pkg_resources

def check_requirements():
    """
    Checks if all requirements in requirements.txt are satisfied.
    Returns 0 if all good, 1 if missing.
    """
    try:
        # 1. Read strict requirements
        with open('requirements.txt', 'r') as f:
            requirements = [line.strip() for line in f if line.strip() and not line.startswith('#')]
        
        missing = []
        for req in requirements:
            try:
                pkg_resources.require(req)
            except Exception:
                missing.append(req)
        
        if missing:
            print(f"[VERIFY] Missing packages: {', '.join(missing)}")
            return False
            
        # 2. Double check critical imports (sometimes pkg_resources is fooled)
        critical_modules = ['livekit', 'PySide6', 'cv2', 'deepface', 'supabase']
        for mod in critical_modules:
            if importlib.util.find_spec(mod) is None and importlib.util.find_spec(mod.lower()) is None:
                # cv2 is opencv-python
                if mod == 'cv2':
                    if importlib.util.find_spec('cv2') is None:
                       print(f"[VERIFY] Critical module missing: {mod}")
                       return False
                else:
                    print(f"[VERIFY] Critical module missing: {mod}")
                    return False

        return True

    except Exception as e:
        print(f"[VERIFY] Error checking environment: {e}")
        return False

if __name__ == "__main__":
    if check_requirements():
        sys.exit(0)
    else:
        sys.exit(1)
