import sys

from mic_reveal import main

if __name__ == "__main__":
    raise SystemExit(main(["colored", *sys.argv[1:]]))
