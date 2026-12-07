"""Single entry point for the Windows exe (eTebligatTakibi.exe).

    eTebligatTakibi.exe                     real panel (same as: python app.py)
    eTebligatTakibi.exe --demo              demo with fictitious data (same as: python demo.py), no GIB connection
    eTebligatTakibi.exe --help              this text
Other flags are passed through: --tarayici-acma (do not open the browser), --sifirla (demo: reset data).
"""
from __future__ import annotations

import sys


def main() -> None:
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:
        print(__doc__)
        return
    if "--demo" in args:
        import demo

        demo.main()
        return
    import app

    app.main()


if __name__ == "__main__":
    main()
