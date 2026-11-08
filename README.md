# Futuree

Futuree is a small, beginner-friendly programming language with a Python
compiler and a stack-based virtual machine. It uses only Python 3's standard
library.

## Run a program

From the project folder, run a source file:

```text
python futuree.py examples/triangle.futuree
```

To print the instructions before the program runs:

```text
python futuree.py --bytecode examples/triangle.futuree
```

Launch the editor interface to open, edit, and run `.futuree` files:

```text
python futuree.py --gui
```

In the editor, choose **Examples** to select a sample program, **Run** to
execute it, and **Guide** to open this language guide. Programs that use
`verify` ask for input while running.

## Language guide

- `int` declares an integer; `doub` declares a decimal number.
- `int first, second:` declares multiple uninitialized integer variables.
- `doub area = width * height:` declares and initializes one variable.
- `verify(%first = int):` reads an integer into a declared variable.
  Use `doub` instead of `int` to read a decimal number.
- `display("Area: " @area):` prints text and a variable. Variables can also
  be interpolated inside quoted text, for example
  `display("Area: @area"):`. Use `\n` and `\t` for newline and tab characters
  inside strings.
- Every statement ends with a colon (`:`).
- Expressions support `+`, `-`, `*`, `/`, parentheses, numeric literals, and
  declared variables. Multiplication and division bind more tightly than
  addition and subtraction. Unary `+` and `-` are supported.

Division always produces a decimal number. For example, `1 / 2` is `0.5`.
Assigning an integer-valued expression to `doub` is allowed, but assigning a
decimal expression to `int` is a type error. A declared variable has no value
until an initializer or `verify` assigns one. This first version does not
support loops, functions, comparisons, or comments.

An optional `code` header and a standalone closing quote can frame a program,
as shown in the examples. They are optional; quotes inside statements delimit
ordinary strings.

## Examples

Run any of these from the project folder with
`python futuree.py examples/<name>.futuree`. The greeting and arithmetic
examples run without input. The triangle and average examples prompt for
values.

### Greeting — `examples/greeting.futuree`

```futuree
code "
display("Welcome to Futuree!"):
display("Write a statement, end it with a colon, and run it."):
"
```

### Integer arithmetic — `examples/integer_math.futuree`

```futuree
code "
int first = 8:
int second = 3:
int total = first + second:
int precedence = first + second * 2:
int grouped = (first + second) * 2:
doub quotient = first / second:
display("Total: " @total):
display("Multiplication happens first: " @precedence):
display("Parentheses change the order: " @grouped):
display("Decimal division: " @quotient):
"
```

### Average of two numbers — `examples/average.futuree`

```futuree
code "
int first, second:
display("Enter the first whole number: "):
verify(%first = int):
display("Enter the second whole number: "):
verify(%second = int):
doub average = (first + second) / 2:
display("The average is: " @average):
"
```

### Triangle area — `examples/triangle.futuree`

This example reads decimal values and calculates
`(base * height) / 2`.

## How the compiler works

1. **Tokenizer** (`futuree_lang/lexer.py`) groups source characters into
   tokens and records their line and column.
2. **Parser** (`futuree_lang/parser.py`) validates the syntax and builds a
   tree of declarations, input/output statements, and arithmetic expressions.
3. **Compiler** (`futuree_lang/compiler.py`) checks variable declarations and
   types, then emits stack instructions such as `PUSH`, `LOAD`, and `MULTIPLY`.
4. **Virtual machine** (`futuree_lang/vm.py`) executes the instructions and
   manages the variable store.

`futuree.py` connects these stages and provides the command-line interface.
