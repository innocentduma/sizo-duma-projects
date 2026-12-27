import importlib, sys
bad = []
if sys.version_info < (3, 12):
    bad.append(f"Python {sys.version.split()[0]} found; actuarialnam needs 3.12+")
for mod in ["torch", "sklearn", "statsmodels", "actuarialnam", "numpy", "pandas", "yaml", "matplotlib"]:
    try:
        m = importlib.import_module(mod)
        print(f"OK      {mod} {getattr(m, '__version__', '')}")
    except Exception as e:
        bad.append(f"MISSING {mod}: {e}")
if bad:
    print("\n".join(bad))
    sys.exit(1)
print("Environment OK")
