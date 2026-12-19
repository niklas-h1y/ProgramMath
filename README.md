# ProgramMath

ProgramMath is a tiny, accumulator-based esoteric language with an 8×8 (64-pixel)
toggle screen. The reference interpreter is a single dependency-free Python file.

## Requirements

- Python 3.10 or newer
- No third-party packages

## Run it

Clone the repository and start the menu:

```bash
git clone https://github.com/niklas-h1y/ProgramMath.git
cd ProgramMath
python program_math.py
```

The menu lets you choose a preset, run a source file, or enter interactive mode.

You can also select a mode directly:

```bash
python program_math.py --preset smiley
python program_math.py examples/demo.pmath
python program_math.py --repl
python program_math.py --list-presets
```

Use `--delay 0.05` to pause briefly after each pixel toggle (useful for watching
larger drawings animate). The default delay is zero.

## Language model

Every run starts with:

- `value = 0`, a real-number accumulator.
- An 8×8 grid containing 64 OFF pixels, indexed from 0 to 63.
- Grid index = `row * 8 + column`; row and column are each numbered 0–7.

Whitespace (spaces, tabs, and newlines) and unrecognized characters are ignored.
This means commands can be separated or laid out freely. Commands execute from
left to right. In file and preset mode, each run gets fresh state; in the REPL,
state persists between input lines until `:reset`.

## Commands

| Command | Effect |
| --- | --- |
| `+` | Add 1 to `value`. |
| `-` | Subtract 1 from `value`. |
| `÷` or `/` | Divide `value` by 2. |
| `*` | Multiply `value` by 2. |
| `%` | Set `value` to `value % 2`. |
| `√` or `v` | Set `value` to its square root. A negative value safely becomes 0 (the accumulator stays real-valued). |
| `≠` or `!` | If `value != 0`, skip the next recognized command. |
| `p=` or `=p` | Print `value` without changing the grid. Integral values print without a decimal part. |
| `=` | Toggle pixel `int(value) % 64` and render the grid. |
| `r` | Turn OFF pixel `int(value) % 64`. |
| `R` | Turn OFF all 64 pixels. |
| `n` | Boolean NOT: set `value` to 1 if it is zero, otherwise 0. |
| `a` | Boolean AND: set `value` to 1 only if `value` is nonzero and the pixel at `int(value) % 64` is ON; otherwise 0. |
| `o` | Boolean OR: set `value` to 1 if `value` is nonzero or that pixel is ON; otherwise 0. |
| `gite ; "left code" ; "right code"` | If the pixel at `int(value) % 64` is ON, execute the left quoted source; otherwise execute the right source. |
| `gife ; "left code" ; "right code"` | If that pixel is OFF, execute the left quoted source; otherwise execute the right source. |
| `l[number] { code }` | Execute the block a fixed number of times. Example: `l5 { + = }`. |
| `L { code }` | Repeat the block forever. Stop with Ctrl+C in Python or the Stop button in the browser. |

Loop blocks use braces and can be nested. The loop body is ordinary ProgramMath source; code after the closing brace continues after the loop. A zero-count loop does nothing. Infinite loops intentionally do not terminate unless interrupted.

The two-character print commands are recognized before the single-character
pixel toggle. For example, `p=` prints; it does not print and then toggle.
The `gite` and `gife` commands take two quoted source branches separated by
semicolons; only the selected branch executes. Boolean commands `a` and `o`
read the pixel at the current accumulator index before replacing the accumulator
with 0 or 1. `n` negates the accumulator's truth value.

## Built-in presets

Run any preset with `python program_math.py --preset NAME`, or choose it from
the startup menu.

| Preset | What it demonstrates |
| --- | --- |
| `math_demo` | Arithmetic operations and value printing. |
| `smiley` | A simple face drawn on the 8×8 grid. |
| `checkerboard` | Alternating ON/OFF pixels. |
| `heart` | A pixel-art heart. |
| `conditional_test` | Pixel-conditioned branches using `gite` and `gife`. |
| `logic_demo` | Boolean NOT, AND, and OR with the current pixel. |
| `pixel_condition_demo` | Both conditional branch commands and quoted source. |
| `conways_game_of_life` | A classic five-cell glider starting pattern on the 8×8 grid. |

Preset source is stored in the `PRESETS` dictionary in `program_math.py`.
The drawing presets are ordinary ProgramMath programs generated as sequences
of increments and pixel toggles. `conways_game_of_life` draws the initial state
of a Conway's Game of Life glider; it is a starting pattern, not an automatic
multi-generation simulation.

## Interactive REPL

Start with `python program_math.py --repl` or choose option 3 in the menu.
Type ProgramMath commands and press Enter; each line executes immediately and
uses the same accumulator and screen.

REPL commands:

- `:screen` — redraw the current 8×8 grid.
- `:reset` — reset the accumulator and all pixels to OFF.
- `:help` — show a short help message.
- `:quit`, `:q`, or Ctrl-D — leave the REPL.

## Extending the language

The interpreter separates tokenization (`ProgramMath.tokenize`) from command
execution (`ProgramMath._execute_command`). To add future commands such as
`letter=`, first recognize the multi-character token in `tokenize` before
single-character tokens, then add its behavior to `_execute_command`. This
preserves the longest-command-first rule and keeps the command dispatcher easy
to extend.
