import sys

from mic_reveal import main

if __name__ == "__main__":
    raise SystemExit(main(["highlight", *sys.argv[1:]]))
