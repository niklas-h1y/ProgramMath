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
    "conways_game_of_life": _pixel_program([1, 10, 16, 17, 18]) + " L { G }",
    "bouncing_ball": "L { B }",
    "maze_generator": "Z",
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
        self.stack = []
        self.variables = {}
        self.arrays = {}
        self.functions = {}
        self.loop_break = False
        self.loop_depth = 0
        self.ball = [0, 0, 1, 1]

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
        self.stack.clear(); self.variables.clear(); self.arrays.clear(); self.functions.clear()
        self.ball = [0, 0, 1, 1]; self.loop_break = False; self.loop_depth = 0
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

    def _execute_command(self, command):
        if isinstance(command, tuple):
            op, *args = command
            if op == "var": self.variables[args[0]] = args[1]
            elif op == "get": self.value = self.variables.get(args[0], 0)
            elif op == "array": self.arrays[args[0]] = args[1][:]
            elif op == "push": self.arrays.setdefault(args[0], []).append(args[1])
            elif op == "at":
                arr = self.arrays.get(args[0], [])
                self.value = arr[int(args[1]) % len(arr)] if arr else 0
            elif op == "fn": self.functions[args[0]] = args[1]
            elif op == "call":
                if args[0] not in self.functions: raise ValueError("Unknown function: " + args[0])
                self._execute_tokens(self.functions[args[0]])
            elif op == "rand": self.value = __import__("random").randint(0, max(0, int(args[0])))
            elif op == "input":
                try: self.value = float(input(args[0] + ": "))
                except ValueError: self.value = 0
                self.variables[args[0]] = self.value
            elif op == "cmp": self.value = int(self.value < args[1]) if args[0] == "<" else int(self.value > args[1])
            elif op == "pow": self.value **= args[0]
            return
        if command in ("p=", "=p"): self.output(str(self._display_number(self.value)))
        elif command == "+": self.value += 1
        elif command == "-": self.value -= 1
        elif command in ("÷", "/"): self.value /= 2
        elif command == "*": self.value *= 2
        elif command == "%": self.value %= 2
        elif command in ("√", "v"): self.value = math.sqrt(self.value) if self.value >= 0 else 0
        elif command == "^": self.value **= 2
        elif command == "c": self.value = 0
        elif command == "d": self.stack.append(self.value)
        elif command == "s" and self.stack: self.value, self.stack[-1] = self.stack[-1], self.value
        elif command == "=": self._toggle_pixel()
        elif command == "r": self._reset_pixel()
        elif command == "R": self._reset_board()
        elif command == "f": self.pixels = [True] * 64
        elif command == "I": self.pixels = [not p for p in self.pixels]
        elif command == "H": self.pixels = [self.pixels[row*8+(col+1)%8] for row in range(8) for col in range(8)]
        elif command == "M": self.pixels = [self.pixels[row*8+7-col] for row in range(8) for col in range(8)]
        elif command == "T": self.pixels = [self.pixels[(7-col)*8+row] for row in range(8) for col in range(8)]
        elif command == "m":
            old = self.pixels[:]; self.pixels = [False]*64
            for i, on in enumerate(old):
                if on: self.pixels[(i+int(self.value))%64] = True
        elif command == "n": self.value = 0 if self.value != 0 else 1
        elif command == "a": self.value = 1 if self.value != 0 and self._pixel_is_on() else 0
        elif command == "o": self.value = 1 if self.value != 0 or self._pixel_is_on() else 0
        elif command == "G":
            old=self.pixels[:]
            for y in range(8):
                for x in range(8):
                    n=sum(old[((y+dy)%8)*8+(x+dx)%8] for dy in (-1,0,1) for dx in (-1,0,1) if dx or dy)
                    self.pixels[y*8+x] = n==3 or (old[y*8+x] and n==2)
            if self.render_enabled: self.render(); time.sleep(self.delay or 0.12)
        elif command == "B":
            x,y,dx,dy=self.ball
            self.pixels=[False]*64; self.pixels[y*8+x]=True
            if x+dx<0 or x+dx>7: dx=-dx
            if y+dy<0 or y+dy>7: dy=-dy
            self.ball=[x+dx,y+dy,dx,dy]
            if self.render_enabled: self.render(); time.sleep(self.delay or 0.12)
        elif command == "Z":
            import random
            self.pixels=[True]*64
            start=(1,1); stack=[start]; visited={start}; self.pixels[9]=False
            while stack:
                x,y=stack[-1]
                choices=[(x+dx,y+dy) for dx,dy in ((2,0),(-2,0),(0,2),(0,-2))
                         if 1<=x+dx<=5 and 1<=y+dy<=5 and (x+dx,y+dy) not in visited]
                if not choices: stack.pop(); continue
                nx,ny=random.choice(choices); self.pixels[((y+ny)//2)*8+(x+nx)//2]=False
                self.pixels[ny*8+nx]=False; visited.add((nx,ny)); stack.append((nx,ny))
            self.pixels[1*8]=False; self.pixels[5*8+6]=False; self.pixels[5*8+7]=False
            if self.render_enabled: self.render()

        if self.render_enabled and command in ("f", "I", "H", "M", "T", "m"):
            self.render()

    @staticmethod
    def tokenize(source: str) -> list:
        """Tokenize simple commands, structured statements and nested blocks."""
        pattern = r'(?:var|set)\s+\w+\s*=\s*-?\d+(?:\.\d+)?|array\s+\w+\s*=\s*\[[^]]*\]|push\s+\w+\s+-?\d+(?:\.\d+)?|at\s+\w+\s+-?\d+(?:\.\d+)?|(?:get|call|input)\s+\w+|rand\s+\d+|fn\s+\w+\s*\{|l\d*\s*\{|L\s*\{|[<>]\s*-?\d+(?:\.\d+)?|\^\s*-?\d+(?:\.\d+)?|gi(?:te|fe)\s*;\s*"[^"]*"\s*;\s*"[^"]*"|p=|=p|[{}]|.'
        source = re.sub(r"#[^\n]*", "", source)
        raw = re.findall(pattern, source, re.S)
        tokens=[]; i=0
        while i < len(raw):
            t=raw[i]; i+=1
            if t.isspace(): continue
            if t.startswith("var ") or t.startswith("set "):
                m=re.match(r"(?:var|set)\s+(\w+)\s*=\s*(-?[\d.]+)",t); tokens.append(("var",m[1],float(m[2]))); continue
            if t.startswith("array "):
                m=re.match(r"array\s+(\w+)\s*=\s*\[([^]]*)\]",t); tokens.append(("array",m[1],[float(x) for x in m[2].split(",") if x.strip()])); continue
            m=re.match(r"(get|call|input)\s+(\w+)",t)
            if m: tokens.append((m[1],m[2])); continue
            m=re.match(r"(push|at)\s+(\w+)\s+(-?[\d.]+)",t)
            if m: tokens.append((m[1],m[2],float(m[3]))); continue
            if t.startswith("rand "): tokens.append(("rand",float(t.split()[1]))); continue
            if t.startswith("fn "):
                name=t.split()[1]; body,i=ProgramMath._read_block(raw,i); tokens.append(("fn",name,body)); continue
            if t.startswith("l") or t.startswith("L"):
                count=None if t.startswith("L") else int(re.search(r"\d+",t)[0])
                body,i=ProgramMath._read_block(raw,i); tokens.append(("loop",count,body)); continue
            if t.startswith("gite") or t.startswith("gife"):
                m=re.match(r'(gite|gife)\s*;\s*"([^"]*)"\s*;\s*"([^"]*)"',t); tokens.append((m[1],m[2],m[3])); continue
            if t.startswith("<") or t.startswith(">"): tokens.append(("cmp",t[0],float(t[1:]))); continue
            if t.startswith("^"): tokens.append(("pow",float(t[1:]))); continue
            if t in ("}", "{"): raise ValueError("Unexpected brace.")
            if t in ("p=","=p") or t in "+-÷/*%√v≠!=rRnaocdsmfIHMT^bGBZ": tokens.append(t)
        return tokens

    @staticmethod
    def _read_block(raw, i):
        body=[]
        while i < len(raw):
            t=raw[i]; i+=1
            if t=="}": return body,i
            if t.isspace(): continue
            if t.startswith("l") or t.startswith("L"):
                count=None if t.startswith("L") else int(re.search(r"\d+",t)[0])
                nested,i=ProgramMath._read_block(raw,i); body.append(("loop",count,nested))
            else: body.extend(ProgramMath.tokenize(t))
        raise ValueError("Unclosed block: missing '}'.")

    def _execute_tokens(self, commands):
        i=0
        while i < len(commands) and not self.loop_break:
            cmd=commands[i]; i+=1
            if cmd == "b":
                if self.loop_depth:
                    self.loop_break=True
                    return
                continue
            if isinstance(cmd,tuple):
                if cmd[0]=="loop":
                    _,count,body=cmd; n=0; self.loop_depth += 1
                    while (count is None or n<count) and not self.loop_break:
                        self._execute_tokens(body); n+=1
                    self.loop_depth -= 1; self.loop_break=False
                elif cmd[0] in ("gite","gife"):
                    on=self._pixel_is_on(); left=on if cmd[0]=="gite" else not on
                    self.execute(cmd[1] if left else cmd[2])
                else: self._execute_command(cmd)
                continue
            if cmd in ("≠","!"):
                if self.value != 0 and i < len(commands): i+=1
            else: self._execute_command(cmd)

    def execute(self, source: str) -> None:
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
