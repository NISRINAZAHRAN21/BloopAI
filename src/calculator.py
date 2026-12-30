"""Deterministic arithmetic. Indonesian grouping by default; no eval or execution."""
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
import ast
import re
import statistics

NUM = r"[-+]?(?:\d+(?:[.,]\d+)*|[.,]\d+)"
@dataclass(frozen=True)
class Calculation:
    kind: str
    detail: str
    result: str

def number(value):
    s = value.strip()
    if len(s) > 70:
        raise ValueError("Angka terlalu panjang")
    if "." in s and "," in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif re.fullmatch(r"[+-]?\d{1,3}(?:\.\d{3})+", s):
        s = s.replace(".", "")
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)", s):
        raise ValueError("Format angka tidak dikenali")
    return Fraction(Decimal(s))

def fmt(n):
    if n.denominator == 1:
        return str(n.numerator)
    with localcontext() as ctx:
        ctx.prec = 26
        d = Decimal(n.numerator) / Decimal(n.denominator)
    s = format(d, "f").rstrip("0").rstrip(".")
    if Fraction(Decimal(s)) == n:
        return s
    return f"{n.numerator}/{n.denominator} (≈ {s})"

def exact(expression):
    if len(expression) > 180:
        raise ValueError("Ekspresi terlalu panjang")
    expr = expression.translate(str.maketrans({"×":"*", "÷":"/", "−":"-", "²":"^2", "³":"^3"})).replace("^", "**")
    # Replace numbers with numbered references to preserve exact digits, including long decimals.
    values = []
    def replace(m):
        values.append(number(m[0]))
        return f"v{len(values)-1}"
    expr = re.sub(r"\d+(?:[.,]\d+)*|[.,]\d+", replace, expr)
    if re.search(r"[^v0-9+*/%(). -]", expr) or re.search(r"//|\.\.", expr):
        raise ValueError("Operator tidak didukung")
    tree = ast.parse(expr, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError("Ekspresi terlalu kompleks")
    def walk(node):
        if isinstance(node, ast.Name) and re.fullmatch(r"v\d+", node.id):
            return values[int(node.id[1:])]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            a = walk(node.operand)
            return a if isinstance(node.op, ast.UAdd) else -a
        if not isinstance(node, ast.BinOp):
            raise ValueError("Ekspresi tidak aman")
        a, b = walk(node.left), walk(node.right)
        op = type(node.op)
        if op is ast.Add: c = a + b
        elif op is ast.Sub: c = a - b
        elif op is ast.Mult: c = a * b
        elif op is ast.Div: c = a / b
        elif op is ast.Mod: c = a % b
        elif op is ast.Pow:
            if b.denominator != 1 or abs(b) > 20 or max(a.numerator.bit_length(), a.denominator.bit_length()) * abs(b) > 4096:
                raise ValueError("Pangkat terlalu besar")
            c = a ** int(b)
        else: raise ValueError("Operator tidak didukung")
        if max(c.numerator.bit_length(), c.denominator.bit_length()) > 4096:
            raise ValueError("Hasil terlalu besar")
        return c
    return walk(tree.body)

# Factors relative to base unit.
GROUPS = (
    {"mm":"0.001","cm":"0.01","m":"1","km":"1000","inci":"0.0254","ft":"0.3048"},
    {"mg":"0.000001","g":"0.001","kg":"1","ton":"1000"},
    {"detik":"1","menit":"60","jam":"3600","hari":"86400","minggu":"604800"},
    {"ml":"0.001","l":"1","m3":"1000"},
)
ALIAS = {"meter":"m","kilometer":"km","sentimeter":"cm","milimeter":"mm","kilogram":"kg","gram":"g","gr":"g","liter":"l","mililiter":"ml","inch":"inci"}
def calculate(question):
    q = question.casefold().strip()
    if len(q) > 1200 or not re.search(r"\d", q):
        return None
    def result(kind, detail, value):
        return Calculation(kind, detail, fmt(value))
    try:
        # E.g. harga Rp250.000 diskon 20%, diskon 20% dari 150.000.
        for pat, reverse in [
            (rf"(?:harga|modal|subtotal)\s*(?:rp\s*)?({NUM}).*?\b(diskon|potongan|pajak|ppn|markup)\s*({NUM})\s*%", False),
            (rf"(diskon|potongan|pajak|ppn|markup)\s*({NUM})\s*%\s*(?:dari|untuk)\s*(?:harga\s*)?(?:rp\s*)?({NUM})", True)]:
            m = re.search(pat, q)
            if m and q.count("%") == 1:
                price, kind, rate = (m[3], m[1], m[2]) if reverse else m.groups()
                p, r = number(price), number(rate)
                if p < 0 or r < 0 or (kind in ("diskon","potongan") and r > 100):
                    return None
                change = p * r / 100
                total = p - change if kind in ("diskon","potongan") else p + change
                return result(kind, f"Nilai awal {fmt(p)}. {fmt(r)}% × {fmt(p)} = {fmt(change)}. Nilai akhir = {fmt(total)}.", total)
        if (m := re.search(rf"({NUM})\s*%\s*(?:dari|of)\s*(?:rp\s*)?({NUM})", q)) and q.count("%") == 1:
            a,b = map(number,m.groups())
            return result("persentase", f"{fmt(a)} ÷ 100 × {fmt(b)} = {fmt(a*b/100)}", a*b/100)
        if (m := re.search(rf"({NUM})\s*%\s*(?:dari|of)", q)) and not re.search(r"\d",q[m.end():]):
            return None
        if (m := re.search(rf"(?:persentase|persen|%)\s*(?:kenaikan|penurunan|perubahan).*?dari\s*(?:rp\s*)?({NUM})\s*(?:ke|menjadi)\s*(?:rp\s*)?({NUM})", q)):
            a,b = map(number,m.groups())
            c = (b-a)/a*100
            return result("perubahan persentase", f"({fmt(b)} − {fmt(a)}) ÷ {fmt(a)} × 100% = {fmt(c)}%.", c)
        if (m := re.search(rf"({NUM})\s*([a-z][a-z0-9]*)\s*(?:ke|menjadi|=|berapa|to)\s*([a-z][a-z0-9]*)\b",q)):
            n = number(m[1])
            u,v = ALIAS.get(m[2],m[2]), ALIAS.get(m[3],m[3])
            for g in GROUPS:
                if u in g and v in g:
                    ans = n * Fraction(Decimal(g[u])) / Fraction(Decimal(g[v]))
                    return result("konversi satuan",f"{fmt(n)} {u} = {fmt(ans)} {v}",ans)
        if "bunga sederhana" in q:
            p = re.search(rf"(?:modal|pokok|pinjaman)\s*(?:rp\s*)?({NUM})",q)
            r = re.search(rf"(?:bunga|suku bunga)\s*(?:sederhana\s*)?({NUM})\s*%",q)
            t = re.search(rf"(?:selama|tenor)\s*({NUM})\s*(tahun|bulan|hari)",q)
            if p and r and t:
                a,b,c = number(p[1]),number(r[1]),number(t[1])
                c /= {"tahun":1,"bulan":12,"hari":365}[t[2]]
                interest = a*b/100*c
                return result("bunga sederhana",f"Bunga (tarif tahunan) = {fmt(interest)}. Total pokok + bunga = {fmt(a+interest)}.", a+interest)
        if (m := re.fullmatch(r"(?:hitung\s+)?(rata-rata|mean|median)\s*(?:dari|:)\s*(.+?)[?!]?",q)):
            raw = re.split(r"\s*;\s*|,\s+|\s+", m[2])
            if 1 < len(raw) <= 100 and all(re.fullmatch(NUM,x) for x in raw):
                nums = list(map(number, raw))
                ans = statistics.median(nums) if m[1]=="median" else statistics.mean(nums)
                return result(m[1],f"Data: {', '.join(map(fmt,nums))}. {m[1]} = {fmt(ans)}.",ans)
        expr = re.sub(r"^(?:tolong\s+)?(?:hitung(?:kan)?|kalkulasikan|berapa(?: hasil)?(?: dari)?|hasil dari)\s*","",q).strip(" ?!=")
        expr = re.sub(r"\s+ditambah\s+","+",expr)
        expr = re.sub(r"\s+dikurangi\s+","-",expr)
        expr = re.sub(r"\s+(?:dikali|kali)\s+","*",expr)
        expr = re.sub(r"\s+dibagi\s+","/",expr)
        if re.fullmatch(r"[\d.,+*/%()^×÷−²³\s-]+",expr) and re.search(r"[+*/%^-]|[×÷−²³]",expr) and not re.fullmatch(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}",expr):
            ans = exact(expr)
            return result("aritmetika", f"{expr} = {fmt(ans)}",ans)
    except (ValueError, SyntaxError, ZeroDivisionError, ArithmeticError, IndexError):
        return None
    return None
