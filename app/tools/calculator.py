from __future__ import annotations

import ast
import operator
import time
from collections.abc import Callable
from typing import Any

from app.auth.rbac import Permission
from app.auth.schemas import AuthenticatedUser
from app.tools.base import (
    BaseTool,
    ToolResult,
    ToolValidationError,
    compute_input_hash,
)

_BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_ALLOWED_FUNCS: dict[str, Callable[..., float]] = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
}

_MAX_EXPONENT = 100
_MAX_EXPRESSION_LENGTH = 256


class CalculatorTool(BaseTool):
    """Sandboxed deterministic arithmetic evaluator using Python AST."""

    name = "calculator"
    description = "Evaluate deterministic arithmetic expressions safely."
    risk_level = "low"
    required_permission = Permission.TOOL_CALCULATOR
    requires_approval = False

    @classmethod
    def evaluate_expression(cls, expression: str) -> float:
        expr = expression.strip()
        if not expr:
            raise ToolValidationError("Expression must not be empty.")
        if len(expr) > _MAX_EXPRESSION_LENGTH:
            raise ToolValidationError("Expression exceeds maximum length.")

        try:
            tree = ast.parse(expr, mode="eval")
        except SyntaxError as exc:
            raise ToolValidationError("Invalid arithmetic expression.") from exc

        result = cls._eval_node(tree.body)
        if isinstance(result, bool) or not isinstance(result, (int, float)):
            raise ToolValidationError("Expression must evaluate to a number.")
        return float(result)

    @classmethod
    def _eval_node(cls, node: ast.AST) -> Any:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                return node.value
            raise ToolValidationError("Only numeric constants are permitted.")

        if isinstance(node, ast.BinOp):
            op_func = _BINARY_OPS.get(type(node.op))
            if op_func is None:
                raise ToolValidationError("Unsupported arithmetic operator.")
            left = cls._eval_node(node.left)
            right = cls._eval_node(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
                raise ToolValidationError("Exponent exceeds safe limit.")
            if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
                raise ToolValidationError("Division by zero is not allowed.")
            return op_func(left, right)

        if isinstance(node, ast.UnaryOp):
            unary_func = _UNARY_OPS.get(type(node.op))
            if unary_func is None:
                raise ToolValidationError("Unsupported unary operator.")
            return unary_func(cls._eval_node(node.operand))

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.keywords:
                raise ToolValidationError("Unsupported function call.")
            func = _ALLOWED_FUNCS.get(node.func.id)
            if func is None:
                raise ToolValidationError(f"Function '{node.func.id}' is not allowed.")
            args = [cls._eval_node(arg) for arg in node.args]
            return func(*args)

        raise ToolValidationError("Unsupported expression syntax.")

    async def execute(self, user: AuthenticatedUser, expression: str) -> ToolResult:
        start = time.perf_counter()
        input_hash = compute_input_hash({"expression": expression})
        self.authorize(user)
        try:
            value = self.evaluate_expression(expression)
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            formatted = int(value) if value.is_integer() else round(value, 6)
            return ToolResult(
                tool_name=self.name,
                status="success",
                summary=f"{expression.strip()} = {formatted}",
                data={"expression": expression.strip(), "result": formatted},
                latency_ms=latency_ms,
                input_hash=input_hash,
            )
        except ToolValidationError as exc:
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return ToolResult(
                tool_name=self.name,
                status="failed",
                summary="Arithmetic evaluation failed.",
                error=str(exc),
                latency_ms=latency_ms,
                input_hash=input_hash,
            )
