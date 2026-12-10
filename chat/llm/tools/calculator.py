"""Tool: exact arithmetic, done safely (no eval)."""
import ast
import operator

from langchain_core.tools import tool

# Why not just eval(expression)? eval runs ANY Python code, and the expression comes
# from the model (which could be steered by the user). Instead we parse it into a
# syntax tree with the `ast` module and only allow numbers and these operators.
_BINARY_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _evaluate(node):
    """Walk the syntax tree recursively, computing only what is explicitly allowed."""
    if isinstance(node, ast.Expression):
        return _evaluate(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_evaluate(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError('Exponent too large.')  # 9**9**9 would freeze the server
        return _BINARY_OPS[type(node.op)](left, right)
    raise ValueError('Only numbers and + - * / // % ** ( ) are allowed.')


@tool
def calculate(expression: str) -> str:
    """Evaluate an arithmetic expression exactly, e.g. '(12.5 * 4) / 3'.

    Use this for any calculation instead of doing the arithmetic yourself.

    Args:
        expression: Arithmetic using numbers and + - * / // % ** and parentheses.
    """
    try:
        return str(_evaluate(ast.parse(expression.strip(), mode='eval')))
    except ZeroDivisionError:
        return 'Error: division by zero.'
    except (ValueError, SyntaxError, OverflowError) as exc:
        return f'Error: {exc}'
