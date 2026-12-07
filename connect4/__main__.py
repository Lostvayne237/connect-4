"""Allow ``python -m connect4`` as well as ``python -m connect4.main``."""

from connect4.main import main

if __name__ == "__main__":
    main()
