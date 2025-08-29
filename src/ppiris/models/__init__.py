# src/ppiris/models/__init__.py
try:
    from .ppiris import ppIRIS   # common lowercase module name
except Exception:
    try:
        from .ppIRIS import ppIRIS  # if your file really is CamelCase
    except Exception:
        ppIRIS = None

__all__ = ["ppIRIS"]