"""Execute Futuree's simple stack instructions."""

import math
import sys
from typing import Callable, TextIO

from .compiler import Instruction
from .errors import FutureeError, location_message


_UNINITIALIZED = object()


class VirtualMachine:
    """A tiny stack machine with a variable store and console input/output."""

    def __init__(
        self,
        input_fn: Callable[[], str] = input,
        output: TextIO | None = None,
    ):
        self.input_fn = input_fn
        self.output = output or sys.stdout
        self.stack: list[object] = []
        self.variables: dict[str, object] = {}

    def run(self, instructions: list[Instruction]) -> dict[str, object]:
        self.stack = []
        self.variables = {}
        for instruction in instructions:
            self._execute(instruction)
        return {
            name: value
            for name, value in self.variables.items()
            if value is not _UNINITIALIZED
        }

    def _execute(self, instruction: Instruction) -> None:
        op = instruction.opcode
        arg = instruction.argument
        if op == "PUSH":
            self.stack.append(arg)
        elif op == "DECLARE":
            name, _type_name = arg
            self.variables[name] = _UNINITIALIZED
        elif op == "LOAD":
            name = str(arg)
            value = self.variables.get(name, _UNINITIALIZED)
            if value is _UNINITIALIZED:
                raise self._runtime_error(
                    f"Variable '{name}' has not been given a value", instruction.line
                )
            self.stack.append(value)
        elif op == "STORE":
            self.variables[str(arg)] = self._pop(instruction)
        elif op == "READ":
            name, type_name = arg
            self._read_value(str(name), str(type_name), instruction.line)
        elif op == "TO_DOUBLE":
            self.stack.append(float(self._pop(instruction)))
        elif op == "NEGATE":
            self.stack.append(-self._pop(instruction))
        elif op in ("ADD", "SUBTRACT", "MULTIPLY", "DIVIDE"):
            right = self._pop(instruction)
            left = self._pop(instruction)
            try:
                if op == "ADD":
                    result = left + right
                elif op == "SUBTRACT":
                    result = left - right
                elif op == "MULTIPLY":
                    result = left * right
                else:
                    result = left / right
            except ZeroDivisionError:
                raise self._runtime_error("Division by zero", instruction.line) from None
            self.stack.append(result)
        elif op == "DISPLAY":
            count = int(arg)
            values = [self._pop(instruction) for _ in range(count)]
            self.output.write("".join(str(value) for value in reversed(values)) + "\n")
        else:
            raise self._runtime_error(f"Unknown instruction {op!r}", instruction.line)

    def _read_value(self, name: str, type_name: str, line: int) -> None:
        try:
            raw = self.input_fn()
            if type_name == "int":
                value: int | float = int(raw.strip())
            else:
                value = float(raw.strip())
                if not math.isfinite(value):
                    raise ValueError
        except (EOFError, OSError):
            raise self._runtime_error(
                f"No input was available for '{name}'", line
            ) from None
        except ValueError:
            raise self._runtime_error(
                f"Invalid input for '{name}' (expected {type_name})", line
            ) from None
        self.variables[name] = value

    def _pop(self, instruction: Instruction) -> object:
        if not self.stack:
            raise self._runtime_error("Internal error: stack is empty", instruction.line)
        return self.stack.pop()

    @staticmethod
    def _runtime_error(message: str, line: int) -> FutureeError:
        return FutureeError(location_message(message, line, 1))
