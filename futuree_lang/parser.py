"""Parse tokens into a small tree that describes a Futuree program."""

from dataclasses import dataclass
import re

from .errors import FutureeError, location_message
from .lexer import Token


@dataclass(frozen=True)
class Number:
    value: int | float
    line: int
    column: int


@dataclass(frozen=True)
class Variable:
    name: str
    line: int
    column: int


@dataclass(frozen=True)
class UnaryExpression:
    operator: str
    operand: object
    line: int
    column: int


@dataclass(frozen=True)
class BinaryExpression:
    operator: str
    left: object
    right: object
    line: int
    column: int


Expression = Number | Variable | UnaryExpression | BinaryExpression


@dataclass(frozen=True)
class Declaration:
    type_name: str
    names: list[Token]
    initializer: Expression | None
    line: int
    column: int


@dataclass(frozen=True)
class Verify:
    name: str
    type_name: str
    line: int
    column: int


@dataclass(frozen=True)
class DisplayText:
    text: str
    line: int
    column: int


@dataclass(frozen=True)
class DisplayVariable:
    name: str
    line: int
    column: int


DisplayPart = DisplayText | DisplayVariable


@dataclass(frozen=True)
class Display:
    parts: list[DisplayPart]
    line: int
    column: int


Statement = Declaration | Verify | Display


class Parser:
    """A recursive descent parser for Futuree's first-version grammar."""

    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.current = 0

    def parse(self) -> list[Statement]:
        statements: list[Statement] = []
        while not self._check("EOF"):
            statements.append(self._statement())
        return statements

    def _statement(self) -> Statement:
        if self._word("int") or self._word("doub"):
            return self._declaration()
        if self._word("verify"):
            return self._verify()
        if self._word("display"):
            return self._display()
        token = self._peek()
        raise self._error(token, "Expected a declaration, verify, or display statement")

    def _declaration(self) -> Declaration:
        type_token = self._advance()
        first_name = self._expect("IDENTIFIER", "a variable name")
        names = [first_name]
        initializer: Expression | None = None

        if self._match("EQUALS"):
            initializer = self._expression()
            if len(names) != 1:
                raise self._error(self._previous(), "Only one variable can be initialized here")
        else:
            while self._match("COMMA"):
                names.append(self._expect("IDENTIFIER", "a variable name after ','"))

        self._expect("COLON", "':' after the declaration")
        return Declaration(
            str(type_token.value), names, initializer, type_token.line, type_token.column
        )

    def _verify(self) -> Verify:
        start = self._advance()
        self._expect("LEFT_PAREN", "'(' after verify")
        self._expect("PERCENT", "'%' before the input variable")
        name = self._expect("IDENTIFIER", "the variable that receives input")
        self._expect("EQUALS", "'=' after the input variable")
        type_token = self._expect_type()
        self._expect("RIGHT_PAREN", "')' after the input type")
        self._expect("COLON", "':' after verify")
        return Verify(str(name.value), str(type_token.value), start.line, start.column)

    def _display(self) -> Display:
        start = self._advance()
        self._expect("LEFT_PAREN", "'(' after display")
        parts: list[DisplayPart] = []
        while not self._check("RIGHT_PAREN") and not self._check("EOF"):
            if self._match("COMMA"):
                continue
            if self._match("STRING"):
                token = self._previous()
                parts.extend(self._split_interpolations(str(token.value), token))
                continue
            if self._match("AT"):
                at_token = self._previous()
                name = self._expect("IDENTIFIER", "a variable name after '@'")
                parts.append(
                    DisplayVariable(str(name.value), at_token.line, at_token.column)
                )
                continue
            raise self._error(
                self._peek(), "Expected quoted text or '@variable' in display"
            )
        self._expect("RIGHT_PAREN", "')' after display contents")
        self._expect("COLON", "':' after display")
        return Display(parts, start.line, start.column)

    def _split_interpolations(self, text: str, token: Token) -> list[DisplayPart]:
        """Allow @name inside a string as a convenient spelling too."""

        parts: list[DisplayPart] = []
        cursor = 0
        for match in re.finditer(r"@([A-Za-z_][A-Za-z0-9_]*)", text):
            if match.start() > cursor:
                parts.append(DisplayText(text[cursor : match.start()], token.line, token.column))
            parts.append(DisplayVariable(match.group(1), token.line, token.column))
            cursor = match.end()
        if cursor < len(text) or not parts:
            parts.append(DisplayText(text[cursor:], token.line, token.column))
        return parts

    def _expression(self) -> Expression:
        return self._addition()

    def _addition(self) -> Expression:
        expression = self._multiplication()
        while self._match("PLUS", "MINUS"):
            operator = self._previous()
            right = self._multiplication()
            expression = BinaryExpression(
                str(operator.value), expression, right, operator.line, operator.column
            )
        return expression

    def _multiplication(self) -> Expression:
        expression = self._unary()
        while self._match("STAR", "SLASH"):
            operator = self._previous()
            right = self._unary()
            expression = BinaryExpression(
                str(operator.value), expression, right, operator.line, operator.column
            )
        return expression

    def _unary(self) -> Expression:
        if self._match("PLUS", "MINUS"):
            operator = self._previous()
            return UnaryExpression(
                str(operator.value),
                self._unary(),
                operator.line,
                operator.column,
            )
        return self._primary()

    def _primary(self) -> Expression:
        if self._match("NUMBER"):
            token = self._previous()
            return Number(token.value, token.line, token.column)
        if self._match("IDENTIFIER"):
            token = self._previous()
            return Variable(str(token.value), token.line, token.column)
        if self._match("LEFT_PAREN"):
            expression = self._expression()
            self._expect("RIGHT_PAREN", "')' after the expression")
            return expression
        raise self._error(self._peek(), "Expected a number, variable, or parenthesized expression")

    def _expect_type(self) -> Token:
        token = self._expect("IDENTIFIER", "'int' or 'doub'")
        if token.value not in ("int", "doub"):
            raise self._error(token, "Expected type 'int' or 'doub'")
        return token

    def _word(self, word: str) -> bool:
        return self._check("IDENTIFIER") and self._peek().value == word

    def _check(self, kind: str) -> bool:
        return self._peek().kind == kind

    def _match(self, *kinds: str) -> bool:
        if self._peek().kind in kinds:
            self._advance()
            return True
        return False

    def _expect(self, kind: str, description: str) -> Token:
        if self._check(kind):
            return self._advance()
        raise self._error(self._peek(), f"Expected {description}")

    def _advance(self) -> Token:
        token = self._peek()
        if token.kind != "EOF":
            self.current += 1
        return token

    def _peek(self) -> Token:
        return self.tokens[self.current]

    def _previous(self) -> Token:
        return self.tokens[self.current - 1]

    @staticmethod
    def _error(token: Token, message: str) -> FutureeError:
        return FutureeError(location_message(message, token.line, token.column))
