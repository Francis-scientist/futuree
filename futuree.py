"""Command-line entry point for the Futuree compiler and virtual machine."""

import argparse
from pathlib import Path
import sys

from futuree_lang import Compiler, Parser, VirtualMachine, tokenize
from futuree_lang.errors import FutureeError


def main() -> int:
    argument_parser = argparse.ArgumentParser(
        description="Compile and run a Futuree source file."
    )
    argument_parser.add_argument(
        "--bytecode",
        action="store_true",
        help="show the stack instructions before running the program",
    )
    argument_parser.add_argument(
        "--gui",
        action="store_true",
        help="launch the Futuree editor interface",
    )
    argument_parser.add_argument(
        "source",
        nargs="?",
        type=Path,
        help="a .futuree source file",
    )
    arguments = argument_parser.parse_args()

    if arguments.gui:
        from futuree_gui import main as gui_main

        return gui_main()

    if arguments.source is None:
        argument_parser.error("a source file is required unless --gui is used")

    try:
        source = arguments.source.read_text(encoding="utf-8")
        tokens = tokenize(source)
        syntax_tree = Parser(tokens).parse()
        instructions = Compiler().compile(syntax_tree)
        if arguments.bytecode:
            for number, instruction in enumerate(instructions):
                print(f"{number:04} {instruction}")
        VirtualMachine().run(instructions)
    except (FutureeError, OSError, UnicodeError) as error:
        print(f"Futuree error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
