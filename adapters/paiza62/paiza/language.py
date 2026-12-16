"""A small deterministic expression interpreter. Never compile or eval guest input."""

import ast
import operator

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}
CMP = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}
FUNCS = {
    "min": min,
    "max": max,
    "sum": sum,
    "len": len,
    "abs": abs,
    "get": lambda d, key, default: d.get(key, default),
    "values": lambda d: list(d.values()),
}
ALLOWED = (
    ast.Module,
    ast.Assign,
    ast.Name,
    ast.Store,
    ast.Load,
    ast.Expr,
    ast.Constant,
    ast.Dict,
    ast.Subscript,
    ast.IfExp,
    ast.UnaryOp,
    ast.USub,
    ast.Not,
    ast.BoolOp,
    ast.And,
    ast.Or,
    ast.BinOp,
    ast.Compare,
    ast.Call,
    ast.ListComp,
    ast.comprehension,
    *OPS,
    *CMP,
)


def check(ok):
    if not ok:
        raise ValueError("invalid program")


def bounded(x):
    if type(x) is int:
        check(abs(x) < 2**63)
    return x


class Program:
    def __init__(self, code):
        check(type(code) is str and 0 < len(code.encode()) <= 3072)
        tree = ast.parse(code)
        nodes = list(ast.walk(tree))
        check(len(nodes) <= 320 and all(type(n) in ALLOWED for n in nodes))
        check(tree.body and isinstance(tree.body[-1], ast.Expr))
        for line in tree.body[:-1]:
            check(
                isinstance(line, ast.Assign)
                and len(line.targets) == 1
                and isinstance(line.targets[0], ast.Name)
            )
        for n in nodes:
            if isinstance(n, ast.Constant):
                check(type(n.value) in (int, str, bool, type(None)))
                bounded(n.value)
            if isinstance(n, ast.Call):
                check(isinstance(n.func, ast.Name) and n.func.id in (*FUNCS, "history"))
            if isinstance(n, ast.Dict):
                check(
                    all(
                        isinstance(k, ast.Constant) and type(k.value) is str
                        for k in n.keys
                    )
                )
                check(len({k.value for k in n.keys}) == len(n.keys))
            if isinstance(n, ast.comprehension):
                check(isinstance(n.target, ast.Name) and not n.is_async)
            if isinstance(n, ast.ListComp):
                check(len(n.generators) == 1)
        self.lines = tree.body

    def run(self, event, history):
        fuel = 4096
        env = {"e": event}
        funcs = {**FUNCS, "history": history}

        def read(n):
            nonlocal fuel
            fuel -= 1
            check(fuel >= 0)
            if isinstance(n, ast.Constant):
                return n.value
            if isinstance(n, ast.Name):
                return env[n.id]
            if isinstance(n, ast.Subscript):
                return read(n.value)[read(n.slice)]
            if isinstance(n, ast.IfExp):
                return read(n.body if read(n.test) else n.orelse)
            if isinstance(n, ast.UnaryOp):
                x = read(n.operand)
                if isinstance(n.op, ast.Not):
                    return not x
                check(type(x) is int)
                return bounded(-x)
            if isinstance(n, ast.BoolOp):
                for v in n.values:
                    item = read(v)
                    if bool(item) == isinstance(n.op, ast.Or):
                        break
                return item
            if isinstance(n, ast.BinOp):
                x, y = read(n.left), read(n.right)
                check(type(x) is type(y) is int)
                return bounded(OPS[type(n.op)](x, y))
            if isinstance(n, ast.Compare):
                x = read(n.left)
                for op, rhs in zip(n.ops, n.comparators):
                    y = read(rhs)
                    check(
                        type(x) in (int, bool, str, type(None))
                        and type(y) in (int, bool, str, type(None))
                    )
                    if not CMP[type(op)](x, y):
                        return False
                    x = y
                return True
            if isinstance(n, ast.ListComp):
                gen = n.generators[0]
                seq = read(gen.iter)
                check(type(seq) in (list, dict) and len(seq) <= 128)
                old = env.copy()
                result = []
                for v in seq:
                    env[gen.target.id] = v
                    if all(read(cond) for cond in gen.ifs):
                        val = read(n.elt)
                        check(type(val) in (int, bool, str, type(None)))
                        result.append(val)
                env.clear()
                env.update(old)
                return result
            if isinstance(n, ast.Call):
                args = [read(arg) for arg in n.args]
                if n.func.id in ("min", "max", "sum"):
                    if len(args) == 1:
                        check(
                            type(args[0]) is list
                            and all(type(v) is int for v in args[0])
                        )
                    else:
                        check(n.func.id != "sum" and all(type(v) is int for v in args))
                return bounded(funcs[n.func.id](*args))
            if isinstance(n, ast.Dict):
                out = {k.value: read(v) for k, v in zip(n.keys, n.values)}
                check(
                    all(type(v) in (int, bool, str, type(None)) for v in out.values())
                )
                return out
            raise ValueError("unsupported expression")

        for line in self.lines[:-1]:
            name = line.targets[0].id
            check(name != "e")
            env[name] = read(line.value)
        return read(self.lines[-1].value)
