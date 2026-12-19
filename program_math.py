#!/usr/bin/env python3
"""ProgramMath: a tiny accumulator-and-pixel-grid interpreter.

Run with: python program_math.py
          python program_math.py example.pmath
          python program_math.py --preset smiley
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import time
from pathlib import Path
from typing import Callable

WIDTH = 8
PIXEL_COUNT = WIDTH * WIDTH
ON = "⬛"
OFF = "⬜"


def _pixel_program(indices: list[int]) -> str:
    """Build a compact program that turns on sorted pixel indices."""
    code: list[str] = []
    position = 0
    for index in sorted(set(indices)):
        if not 0 <= index < PIXEL_COUNT:
            raise ValueError(f"Pixel index out of range: {index}")
        code.extend("+" for _ in range(index - position))
        code.append("=")
        position = index
    return " ".join(code)


# Presets are ordinary ProgramMath source. Add or edit entries here.
PRESETS: dict[str, str] = {
    "math_demo": "+ + + p= ÷ p= * p= % p= √ p=",
    "smiley": _pixel_program([
        10, 11, 12, 13, 17, 22, 26, 29, 34, 37, 42, 45, 51, 52, 53,
    ]),
    "checkerboard": _pixel_program([
        row * WIDTH + col
        for row in range(WIDTH)
        for col in range(WIDTH)
        if (row + col) % 2 == 0
    ]),
    "heart": _pixel_program([
        3, 4,
        10, 11, 12, 13,
        17, 18, 19, 20, 21, 22,
        25, 26, 27, 28, 29, 30,
        34, 35, 36, 37, 38,
        43, 44,
        51,
    ]),
    "conditional_test": '+ + + = gite ; "p=+" ; "p=-" gife ; "p=+" ; "p=-" p=',
    "logic_demo": '+ + + = a p= n p= = o p= n p=',
    "pixel_condition_demo": '+ + + = gite ; "p=++" ; "p=--" gife ; "p=+" ; "p=-" p=',
    "conways_game_of_life": _pixel_program([1, 10, 16, 17, 18]),  # Glider seed
}


class ProgramMath:
    """Interpreter state and command dispatch for ProgramMath."""

    def __init__(
        self,
        *,
        render: bool = True,
        delay: float = 0.0,
        output: Callable[[str], None] = print,
    ) -> None:
        self.value: float = 0
        self.pixels: list[bool] = [False] * PIXEL_COUNT
        self.render_enabled = render
        self.delay = max(0.0, delay)
        self.output = output

    @staticmethod
    def _display_number(number: float) -> int | float:
        """Avoid displaying integral floats with a trailing .0."""
        if isinstance(number, int):
            return number
        if math.isfinite(number) and number.is_integer():
            return int(number)
        return number

    def render(self) -> None:
        """Print the current 8x8 grid with row/column guides."""
        self.output("    0 1 2 3 4 5 6 7")
        self.output("   -----------------")
        for row in range(WIDTH):
            cells = " ".join(
                ON if self.pixels[row * WIDTH + col] else OFF
                for col in range(WIDTH)
            )
            self.output(f"{row} | {cells}")
        self.output(f"value = {self._display_number(self.value)}")

    def reset(self) -> None:
        self.value = 0
        self.pixels = [False] * PIXEL_COUNT
        self.output("ProgramMath state reset.")
        if self.render_enabled:
            self.render()

    def _toggle_pixel(self) -> None:
        index = int(self.value) % PIXEL_COUNT
        self.pixels[index] = not self.pixels[index]
        if self.render_enabled:
            self.render()
            if self.delay:
                time.sleep(self.delay)

    def _reset_pixel(self) -> None:
        index = int(self.value) % PIXEL_COUNT
        self.pixels[index] = False
        if self.render_enabled:
            self.render()

    def _reset_board(self) -> None:
        self.pixels = [False] * PIXEL_COUNT
        if self.render_enabled:
            self.render()

    def _pixel_is_on(self) -> bool:
        return self.pixels[int(self.value) % PIXEL_COUNT]

    def _execute_command(self, command: str) -> None:
        if command in ("p=", "=p"):
            self.output(str(self._display_number(self.value)))
        elif command == "+":
            self.value += 1
        elif command == "-":
            self.value -= 1
        elif command in ("÷", "/"):
            self.value /= 2
        elif command == "*":
            self.value *= 2
        elif command == "%":
            self.value %= 2
        elif command in ("√", "v"):
            # Real-valued accumulator: a negative square root safely becomes 0.
            self.value = math.sqrt(self.value) if self.value >= 0 else 0
        elif command == "=":
            self._toggle_pixel()
        elif command == "r":
            self._reset_pixel()
        elif command == "R":
            self._reset_board()
        elif command == "n":
            self.value = 0 if self.value != 0 else 1
        elif command == "a":
            self.value = 1 if self.value != 0 and self._pixel_is_on() else 0
        elif command == "o":
            self.value = 1 if self.value != 0 or self._pixel_is_on() else 0
        # The tokenizer only emits recognized single-character commands.

    @staticmethod
    def tokenize(source: str) -> list:
        """Parse commands, conditional branches, and nested loop blocks."""
        conditional = re.compile(
            r'(gite|gife)\s*;\s*"((?:\\.|[^"\\])*)"\s*;\s*"((?:\\.|[^"\\])*)"',
            re.DOTALL,
        )
        def parse(position: int, in_block: bool = False) -> tuple[list, int]:
            commands: list = []
            while position < len(source):
                if source[position].isspace():
                    position += 1
                    continue
                if source[position] == "}":
                    if not in_block:
                        raise ValueError("Unexpected closing brace.")
                    return commands, position + 1
                loop = re.match(r"(l(\d+)|L)\s*\{", source[position:])
                if loop:
                    count = int(loop.group(2)) if loop.group(2) else None
                    body, position = parse(position + loop.end(), True)
                    commands.append(("loop", count, body))
                    continue
                if source[position] == "{":
                    raise ValueError('A loop block must start with l[number] or L, e.g. l3 { + }')
                match = conditional.match(source, position)
                if match:
                    commands.append((match.group(1), match.group(2), match.group(3)))
                    position = match.end()
                    continue
                pair = source[position:position + 2]
                if pair in ("p=", "=p"):
                    commands.append(pair)
                    position += 2
                    continue
                if source.startswith("gite", position) or source.startswith("gife", position):
                    raise ValueError('Conditional syntax: gite/gife ; "left code" ; "right code"')
                char = source[position]
                if char in "+-÷/*%√v≠!=rRnao":
                    commands.append(char)
                position += 1
            if in_block:
                raise ValueError("Unclosed loop block: missing '}'.")
            return commands, position
        return parse(0)[0]

    def _execute_tokens(self, commands: list) -> None:
        i = 0
        while i < len(commands):
            command = commands[i]
            i += 1
            if isinstance(command, tuple):
                if command[0] == "loop":
                    _, count, body = command
                    if count is None:
                        while True:
                            self._execute_tokens(body)
                    else:
                        for _ in range(count):
                            self._execute_tokens(body)
                    continue
                kind, when_true, when_false = command
                pixel_on = self._pixel_is_on()
                take_left = pixel_on if kind == "gite" else not pixel_on
                self.execute(when_true if take_left else when_false)
                continue
            if command in ("≠", "!"):
                if self.value != 0 and i < len(commands):
                    i += 1
                continue
            self._execute_command(command)

    def execute(self, source: str) -> None:
        """Execute source against the current state (state persists between calls)."""
        self._execute_tokens(self.tokenize(source))


def run_preset(name: str, *, delay: float = 0.0) -> None:
    source = PRESETS[name]
    print(f"Running preset: {name}")
    interpreter = ProgramMath(delay=delay)
    interpreter.execute(source)
    print("Preset finished.")


def repl(*, delay: float = 0.0) -> None:
    interpreter = ProgramMath(delay=delay)
    print("ProgramMath interactive mode")
    print("Enter code to execute. Commands: :screen, :reset, :help, :quit")
    while True:
        try:
            line = input("pmath> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        command = line.strip().lower()
        if command in (":quit", ":q", ":exit"):
            break
        if command == ":reset":
            interpreter.reset()
        elif command == ":screen":
            interpreter.render()
        elif command == ":help":
            print("Type ProgramMath source. State persists between lines.")
            print(":screen shows the grid; :reset clears state; :quit exits.")
        elif line.strip():
            interpreter.execute(line)


def choose_mode() -> None:
    print("ProgramMath")
    print("-----------")
    print("1) Choose a built-in preset")
    print("2) Run a .pmath file")
    print("3) Interactive REPL")
    while True:
        try:
            choice = input("Select 1-3 (or q to quit): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if choice in ("q", "quit", "0"):
            return
        if choice == "1":
            names = list(PRESETS)
            for number, name in enumerate(names, 1):
                print(f"{number}) {name}")
            selection = input("Preset name or number: ").strip().lower()
            if selection.isdigit() and 1 <= int(selection) <= len(names):
                selection = names[int(selection) - 1]
            if selection in PRESETS:
                run_preset(selection)
            else:
                print(f"Unknown preset: {selection}")
            return
        if choice == "2":
            filename = input("Path to .pmath file: ").strip()
            run_file(Path(filename))
            return
        if choice == "3":
            repl()
            return
        print("Please enter 1, 2, 3, or q.")


def run_file(path: Path, *, delay: float = 0.0) -> None:
    try:
        source = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Could not read {path}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    interpreter = ProgramMath(delay=delay)
    print(f"Running {path}")
    interpreter.execute(source)
    print("Program finished.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run ProgramMath programs or use the interactive REPL."
    )
    parser.add_argument("file", nargs="?", help="Path to a .pmath source file")
    parser.add_argument("-p", "--preset", choices=sorted(PRESETS),
                        help="Run a built-in preset by name")
    parser.add_argument("--repl", action="store_true",
                        help="Start interactive mode directly")
    parser.add_argument("--list-presets", action="store_true",
                        help="List built-in preset names and exit")
    parser.add_argument("--delay", type=float, default=0.0,
                        help="Seconds to pause after each pixel update (default: 0)")
    args = parser.parse_args()

    if args.delay < 0:
        parser.error("--delay must be zero or greater")
    if args.list_presets:
        for name in PRESETS:
            print(name)
        return
    if args.preset:
        run_preset(args.preset, delay=args.delay)
    elif args.file:
        run_file(Path(args.file), delay=args.delay)
    elif args.repl:
        repl(delay=args.delay)
    else:
        choose_mode()


if __name__ == "__main__":
    main()
