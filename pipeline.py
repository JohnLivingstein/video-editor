"""MushyPolter video pipeline - the one command-line tool for everything.

Examples (PowerShell, from the VideoPipeline folder, with the venv active):
    python pipeline.py doctor
    python pipeline.py check-style mushypolter-longform
    python pipeline.py new-style my-shorts --from mushypolter-longform
"""
import argparse
import sys

# Commands that exist in the spec but are built in a later phase.
NOT_BUILT = {"run": 3, "selftest": 3, "watch": 4, "status": 4, "retry": 4}


def main() -> int:
    parser = argparse.ArgumentParser(description="MushyPolter video pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("doctor", help="check that everything is installed and working")
    p.add_argument("--clip", help="time Whisper on the first 30 s of this recording "
                                  "instead of a computer-voice test clip")
    p.add_argument("--skip-whisper", action="store_true", help="skip the Whisper speed test")

    p = sub.add_parser("check-style", help="validate a style profile")
    p.add_argument("name")

    p = sub.add_parser("new-style", help="copy a style profile as a starting point")
    p.add_argument("name")
    p.add_argument("--from", dest="source", required=True, help="profile to copy")

    for name, phase in NOT_BUILT.items():
        p = sub.add_parser(name, help=f"(built in Phase {phase})")
        p.add_argument("rest", nargs="*")

    args = parser.parse_args()

    if args.command in NOT_BUILT:
        print(f"'{args.command}' isn't built yet - it arrives in Phase {NOT_BUILT[args.command]}. "
              "See PROGRESS.md.")
        return 1

    # Imported here so `--help` works even before the packages are installed.
    if args.command == "doctor":
        from core import doctor
        return 0 if doctor.run(clip=args.clip, skip_whisper=args.skip_whisper) else 1
    from core import style
    if args.command == "check-style":
        return 0 if style.print_check(args.name) else 1
    if args.command == "new-style":
        return 0 if style.new_style(args.name, args.source) else 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
