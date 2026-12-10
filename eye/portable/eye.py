import argparse
from eye_core.server import run
from eye_core.cli import main as cli_main

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="EYE Portable")
    parser.add_argument("--cli", action="store_true", help="Run a one-shot CLI query")
    args, rest = parser.parse_known_args()
    if args.cli:
        import sys
        sys.argv = ["eye"] + rest
        cli_main()
    else:
        run()
