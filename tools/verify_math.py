"""Verify a mathematical expression against an expected result."""
import sys, ast, operator, json

OPS = {ast.Add: operator.add, ast.Sub: operator.sub,
       ast.Mult: operator.mul, ast.Div: operator.truediv}


def _eval(node):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.BinOp):
        return OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_eval(node.operand)
    raise ValueError(f"Unsupported: {ast.dump(node)}")


def verify(expr: str, expected: float, tolerance: float = 0.05) -> dict:
    computed = _eval(ast.parse(expr, mode="eval").body)
    return {"match": abs(computed - expected) < tolerance,
            "computed": computed, "expected": expected}


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python tools/verify_math.py \"<expression>\" <expected> [tolerance]")
        sys.exit(1)
    expr, expected = sys.argv[1], float(sys.argv[2])
    tolerance = float(sys.argv[3]) if len(sys.argv) > 3 else 0.05
    print(json.dumps(verify(expr, expected, tolerance)))
