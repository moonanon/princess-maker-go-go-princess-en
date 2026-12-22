# A tiny MIPS (R3000) assembler for the hook code: one instruction per line, labels as "name:".
#   assemble(text, origin) -> (bytes, {label: address}); jal/j/beq/bne/beqz/bnez take a label or an absolute address.
import re

REG = {n: i for i, n in enumerate(
    "zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra".split())}


def r(x):
    return REG[x.strip().lstrip("$")]


def num(x):
    return int(x, 0)


def R(rs, rt, rd, sh, fn):
    return rs << 21 | rt << 16 | rd << 11 | sh << 6 | fn


def I(op, rs, rt, imm):
    return op << 26 | rs << 21 | rt << 16 | (imm & 0xFFFF)


def assemble(text, origin):
    lines = []
    labels = {}
    pc = origin
    for raw in text.splitlines():
        s = raw.split("#")[0].strip()
        if not s:
            continue
        m = re.match(r"(\w+):\s*(.*)$", s)
        while m:
            labels[m.group(1)] = pc
            s = m.group(2)
            m = re.match(r"(\w+):\s*(.*)$", s)
        if s:
            lines.append((pc, s))
            pc += 4
    out = bytearray()

    def target(x):
        return labels[x] if x in labels else num(x)

    for pc, s in lines:
        op, _, rest = s.partition(" ")
        a = [x.strip() for x in rest.split(",")] if rest else []
        w = None
        if op == "nop":
            w = 0
        elif op in ("addiu", "ori", "andi", "sltiu", "slti"):
            code = {"addiu": 9, "ori": 13, "andi": 12, "sltiu": 11, "slti": 10}[op]
            w = I(code, r(a[1]), r(a[0]), num(a[2]))
        elif op == "lui":
            w = I(15, 0, r(a[0]), num(a[1]))
        elif op in ("lbu", "lw", "sw", "sb", "lhu", "sh"):
            code = {"lbu": 36, "lw": 35, "sw": 43, "sb": 40, "lhu": 37, "sh": 41}[op]
            m = re.match(r"(-?\w+)\((\$?\w+)\)", a[1])
            w = I(code, r(m.group(2)), r(a[0]), num(m.group(1)))
        elif op in ("addu", "subu", "or", "and", "xor", "nor", "sltu", "slt"):
            fn = {"addu": 33, "subu": 35, "or": 37, "and": 36, "xor": 38, "nor": 39, "sltu": 43, "slt": 42}[op]
            w = R(r(a[1]), r(a[2]), r(a[0]), 0, fn)
        elif op == "srlv":
            w = R(r(a[2]), r(a[1]), r(a[0]), 0, 6)
        elif op in ("sll", "srl", "sra"):
            fn = {"sll": 0, "srl": 2, "sra": 3}[op]
            w = R(0, r(a[1]), r(a[0]), num(a[2]), fn)
        elif op == "move":
            w = R(r(a[1]), 0, r(a[0]), 0, 33)
        elif op == "jr":
            w = R(r(a[0]), 0, 0, 0, 8)
        elif op in ("j", "jal"):
            w = (2 if op == "j" else 3) << 26 | (target(a[0]) >> 2) & 0x3FFFFFF
        elif op in ("beq", "bne"):
            off = (target(a[2]) - (pc + 4)) >> 2
            w = I(4 if op == "beq" else 5, r(a[0]), r(a[1]), off)
        elif op in ("beqz", "bnez"):
            off = (target(a[1]) - (pc + 4)) >> 2
            w = I(4 if op == "beqz" else 5, r(a[0]), 0, off)
        else:
            raise ValueError(f"unknown op: {s}")
        out += (w & 0xFFFFFFFF).to_bytes(4, "little")
    return bytes(out), labels
