"""Check Futuree types and translate its syntax tree to stack instructions."""

from dataclasses import dataclass

from .errors import FutureeError, location_message
from .parser import (
    BinaryExpression,
    Declaration,
    Display,
    DisplayText,
    DisplayVariable,
    Expression,
    Number,
    Statement,
    UnaryExpression,
    Variable,
    Verify,
)


@dataclass(frozen=True)
class Instruction:
    """An operation for the virtual machine, with its source line."""

    opcode: str
    argument: object = None
    line: int = 0

    def __str__(self) -> str:
        if self.argument is None:
            return self.opcode
        return f"{self.opcode} {self.argument!r}"


class Compiler:
    """Compile a parsed Futuree program into a list of stack instructions."""

    def __init__(self):
        self.symbols: dict[str, str] = {}
        self.instructions: list[Instruction] = []

    def compile(self, statements: list[Statement]) -> list[Instruction]:
        self.symbols = {}
        self.instructions = []
        for statement in statements:
            self._statement(statement)
        return list(self.instructions)

    def _statement(self, statement: Statement) -> None:
        if isinstance(statement, Declaration):
            self._declaration(statement)
        elif isinstance(statement, Verify):
            self._verify(statement)
        elif isinstance(statement, Display):
            self._display(statement)

    def _declaration(self, statement: Declaration) -> None:
        name_tokens = statement.names
        if statement.initializer is not None:
            name_token = name_tokens[0]
            name = str(name_token.value)
            self._ensure_new_name(name, name_token.line, name_token.column)
            actual_type = self._expression_type(statement.initializer)
            self._check_assignment_type(
                statement.type_name,
                actual_type,
                statement.initializer.line,
                statement.initializer.column,
            )
            self._expression(statement.initializer)
            if statement.type_name == "doub" and actual_type == "int":
                self._emit("TO_DOUBLE", line=statement.initializer.line)
            self.symbols[name] = statement.type_name
            self._emit("DECLARE", (name, statement.type_name), statement.line)
            self._emit("STORE", name, statement.line)
            return

        for name_token in name_tokens:
            name = str(name_token.value)
            self._ensure_new_name(name, name_token.line, name_token.column)
            self.symbols[name] = statement.type_name
            self._emit("DECLARE", (name, statement.type_name), statement.line)

    def _verify(self, statement: Verify) -> None:
        declared_type = self._lookup(statement.name, statement.line, statement.column)
        if declared_type != statement.type_name:
            self._type_error(
                f"Cannot read a {statement.type_name} into '{statement.name}', "
                f"which is declared as {declared_type}",
                statement.line,
                statement.column,
            )
        self._emit("READ", (statement.name, statement.type_name), statement.line)

    def _display(self, statement: Display) -> None:
        count = 0
        for part in statement.parts:
            if isinstance(part, DisplayText):
                self._emit("PUSH", part.text, part.line)
            elif isinstance(part, DisplayVariable):
                self._lookup(part.name, part.line, part.column)
                self._emit("LOAD", part.name, part.line)
            count += 1
        self._emit("DISPLAY", count, statement.line)

    def _expression_type(self, expression: Expression) -> str:
        if isinstance(expression, Number):
            return "doub" if isinstance(expression.value, float) else "int"
        if isinstance(expression, Variable):
            return self._lookup(expression.name, expression.line, expression.column)
        if isinstance(expression, UnaryExpression):
            return self._expression_type(expression.operand)
        if isinstance(expression, BinaryExpression):
            left_type = self._expression_type(expression.left)
            right_type = self._expression_type(expression.right)
            if expression.operator == "/":
                # Division is always decimal, so 1/2 evaluates to 0.5.
                return "doub"
            return "doub" if "doub" in (left_type, right_type) else "int"
        raise TypeError(f"Unknown expression node: {type(expression).__name__}")

    def _expression(self, expression: Expression) -> None:
        if isinstance(expression, Number):
            self._emit("PUSH", expression.value, expression.line)
            return
        if isinstance(expression, Variable):
            self._lookup(expression.name, expression.line, expression.column)
            self._emit("LOAD", expression.name, expression.line)
            return
        if isinstance(expression, UnaryExpression):
            self._expression(expression.operand)
            if expression.operator == "-":
                self._emit("NEGATE", line=expression.line)
            return
        if isinstance(expression, BinaryExpression):
            left_type = self._expression_type(expression.left)
            right_type = self._expression_type(expression.right)
            promote = expression.operator == "/" or "doub" in (left_type, right_type)

            self._expression(expression.left)
            if promote and left_type == "int":
                self._emit("TO_DOUBLE", line=expression.line)
            self._expression(expression.right)
            if promote and right_type == "int":
                self._emit("TO_DOUBLE", line=expression.line)
            opcodes = {"+": "ADD", "-": "SUBTRACT", "*": "MULTIPLY", "/": "DIVIDE"}
            self._emit(opcodes[expression.operator], line=expression.line)
            return
        raise TypeError(f"Unknown expression node: {type(expression).__name__}")

    def _ensure_new_name(self, name: str, line: int, column: int) -> None:
        if name in self.symbols:
            self._type_error(f"Variable '{name}' is already declared", line, column)

    def _lookup(self, name: str, line: int, column: int) -> str:
        if name not in self.symbols:
            self._type_error(f"Variable '{name}' is not declared", line, column)
        return self.symbols[name]

    @staticmethod
    def _check_assignment_type(
        target: str, actual: str, line: int, column: int
    ) -> None:
        if target == "int" and actual == "doub":
            Compiler._type_error(
                "Cannot assign a doub expression to an int variable", line, column
            )

    def _emit(self, opcode: str, argument: object = None, line: int = 0) -> None:
        self.instructions.append(Instruction(opcode, argument, line))

    @staticmethod
    def _type_error(message: str, line: int, column: int) -> None:
        raise FutureeError(location_message(message, line, column))
