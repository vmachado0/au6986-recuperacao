"""Minimal 8051 disassembler with recursive traversal (self-contained)."""
import sys

R = ['R0','R1','R2','R3','R4','R5','R6','R7']
# opcode -> (length, fmt). Operand codes: {d}=direct {d2}=2nd direct {i}=#imm {i16}=#imm16 {a16} {a11} {rel} {b}=bit
T = {}
def s(op, ln, f): T[op] = (ln, f)
s(0x00,1,'NOP'); s(0x02,3,'LJMP {a16}'); s(0x03,1,'RR A'); s(0x04,1,'INC A'); s(0x05,2,'INC {d}')
s(0x06,1,'INC @R0'); s(0x07,1,'INC @R1')
for i in range(8): s(0x08+i,1,f'INC {R[i]}')
s(0x10,3,'JBC {b},{rel3}'); s(0x12,3,'LCALL {a16}'); s(0x13,1,'RRC A'); s(0x14,1,'DEC A'); s(0x15,2,'DEC {d}')
s(0x16,1,'DEC @R0'); s(0x17,1,'DEC @R1')
for i in range(8): s(0x18+i,1,f'DEC {R[i]}')
s(0x20,3,'JB {b},{rel3}'); s(0x22,1,'RET'); s(0x23,1,'RL A'); s(0x24,2,'ADD A,{i}'); s(0x25,2,'ADD A,{d}')
s(0x26,1,'ADD A,@R0'); s(0x27,1,'ADD A,@R1')
for i in range(8): s(0x28+i,1,f'ADD A,{R[i]}')
s(0x30,3,'JNB {b},{rel3}'); s(0x32,1,'RETI'); s(0x33,1,'RLC A'); s(0x34,2,'ADDC A,{i}'); s(0x35,2,'ADDC A,{d}')
s(0x36,1,'ADDC A,@R0'); s(0x37,1,'ADDC A,@R1')
for i in range(8): s(0x38+i,1,f'ADDC A,{R[i]}')
s(0x40,2,'JC {rel}'); s(0x42,2,'ORL {d},A'); s(0x43,3,'ORL {d},{i3}'); s(0x44,2,'ORL A,{i}'); s(0x45,2,'ORL A,{d}')
s(0x46,1,'ORL A,@R0'); s(0x47,1,'ORL A,@R1')
for i in range(8): s(0x48+i,1,f'ORL A,{R[i]}')
s(0x50,2,'JNC {rel}'); s(0x52,2,'ANL {d},A'); s(0x53,3,'ANL {d},{i3}'); s(0x54,2,'ANL A,{i}'); s(0x55,2,'ANL A,{d}')
s(0x56,1,'ANL A,@R0'); s(0x57,1,'ANL A,@R1')
for i in range(8): s(0x58+i,1,f'ANL A,{R[i]}')
s(0x60,2,'JZ {rel}'); s(0x62,2,'XRL {d},A'); s(0x63,3,'XRL {d},{i3}'); s(0x64,2,'XRL A,{i}'); s(0x65,2,'XRL A,{d}')
s(0x66,1,'XRL A,@R0'); s(0x67,1,'XRL A,@R1')
for i in range(8): s(0x68+i,1,f'XRL A,{R[i]}')
s(0x70,2,'JNZ {rel}'); s(0x72,2,'ORL C,{b}'); s(0x73,1,'JMP @A+DPTR'); s(0x74,2,'MOV A,{i}'); s(0x75,3,'MOV {d},{i3}')
s(0x76,2,'MOV @R0,{i}'); s(0x77,2,'MOV @R1,{i}')
for i in range(8): s(0x78+i,2,f'MOV {R[i]},{{i}}')
s(0x80,2,'SJMP {rel}'); s(0x82,2,'ANL C,{b}'); s(0x83,1,'MOVC A,@A+PC'); s(0x84,1,'DIV AB'); s(0x85,3,'MOV {dd},{ds}')
s(0x86,2,'MOV {d},@R0'); s(0x87,2,'MOV {d},@R1')
for i in range(8): s(0x88+i,2,f'MOV {{d}},{R[i]}')
s(0x90,3,'MOV DPTR,{i16}'); s(0x92,2,'MOV {b},C'); s(0x93,1,'MOVC A,@A+DPTR'); s(0x94,2,'SUBB A,{i}'); s(0x95,2,'SUBB A,{d}')
s(0x96,1,'SUBB A,@R0'); s(0x97,1,'SUBB A,@R1')
for i in range(8): s(0x98+i,1,f'SUBB A,{R[i]}')
s(0xA0,2,'ORL C,/{b}'); s(0xA2,2,'MOV C,{b}'); s(0xA3,1,'INC DPTR'); s(0xA4,1,'MUL AB'); s(0xA5,1,'DB A5')
s(0xA6,2,'MOV @R0,{d}'); s(0xA7,2,'MOV @R1,{d}')
for i in range(8): s(0xA8+i,2,f'MOV {R[i]},{{d}}')
s(0xB0,2,'ANL C,/{b}'); s(0xB2,2,'CPL {b}'); s(0xB3,1,'CPL C'); s(0xB4,3,'CJNE A,{i},{rel3}'); s(0xB5,3,'CJNE A,{d},{rel3}')
s(0xB6,3,'CJNE @R0,{i},{rel3}'); s(0xB7,3,'CJNE @R1,{i},{rel3}')
for i in range(8): s(0xB8+i,3,f'CJNE {R[i]},{{i}},{{rel3}}')
s(0xC0,2,'PUSH {d}'); s(0xC2,2,'CLR {b}'); s(0xC3,1,'CLR C'); s(0xC4,1,'SWAP A'); s(0xC5,2,'XCH A,{d}')
s(0xC6,1,'XCH A,@R0'); s(0xC7,1,'XCH A,@R1')
for i in range(8): s(0xC8+i,1,f'XCH A,{R[i]}')
s(0xD0,2,'POP {d}'); s(0xD2,2,'SETB {b}'); s(0xD3,1,'SETB C'); s(0xD4,1,'DA A'); s(0xD5,3,'DJNZ {d},{rel3}')
s(0xD6,1,'XCHD A,@R0'); s(0xD7,1,'XCHD A,@R1')
for i in range(8): s(0xD8+i,2,f'DJNZ {R[i]},{{rel}}')
s(0xE0,1,'MOVX A,@DPTR'); s(0xE2,1,'MOVX A,@R0'); s(0xE3,1,'MOVX A,@R1'); s(0xE4,1,'CLR A'); s(0xE5,2,'MOV A,{d}')
s(0xE6,1,'MOV A,@R0'); s(0xE7,1,'MOV A,@R1')
for i in range(8): s(0xE8+i,1,f'MOV A,{R[i]}')
s(0xF0,1,'MOVX @DPTR,A'); s(0xF2,1,'MOVX @R0,A'); s(0xF3,1,'MOVX @R1,A'); s(0xF4,1,'CPL A'); s(0xF5,2,'MOV {d},A')
s(0xF6,1,'MOV @R0,A'); s(0xF7,1,'MOV @R1,A')
for i in range(8): s(0xF8+i,1,f'MOV {R[i]},A')
for k in range(8):
    s(0x01 + k*0x20, 2, 'AJMP {a11}'); s(0x11 + k*0x20, 2, 'ACALL {a11}')

SFR = {0x81:'SP',0x82:'DPL',0x83:'DPH',0xD0:'PSW',0xE0:'ACC',0xF0:'B',0xA8:'IE',0xB8:'IP',0x80:'P0',0x90:'P1',0xA0:'P2',0xB0:'P3',
       0x87:'PCON',0x88:'TCON',0x89:'TMOD',0x98:'SCON',0x99:'SBUF'}
def dname(v): return SFR.get(v, f'{v:02X}h')
def bname(v):
    if v < 0x80: return f'{0x20 + v//8:02X}h.{v%8}'
    base = v & 0xF8
    return f'{SFR.get(base, f"{base:02X}h")}.{v&7}'

def decode(mem, a):
    op = mem[a]; ln, f = T[op]
    b1 = mem[(a+1) & 0xFFFF]; b2 = mem[(a+2) & 0xFFFF]
    tgt = None; kind = None
    rel = lambda off, n: (a + n + (off - 256 if off > 127 else off)) & 0xFFFF
    out = f
    if '{a16}' in f: tgt = (b1 << 8) | b2; out = out.replace('{a16}', f'{tgt:04X}h')
    if '{a11}' in f: tgt = ((a + 2) & 0xF800) | ((op & 0xE0) << 3) | b1; out = out.replace('{a11}', f'{tgt:04X}h')
    if '{rel3}' in f: tgt = rel(b2, 3); out = out.replace('{rel3}', f'{tgt:04X}h')
    if '{rel}' in f: tgt = rel(b1, 2); out = out.replace('{rel}', f'{tgt:04X}h')
    out = out.replace('{i16}', f'#{(b1<<8)|b2:04X}h').replace('{dd}', dname(b2)).replace('{ds}', dname(b1))
    out = out.replace('{i3}', f'#{b2:02X}h').replace('{i}', f'#{b1:02X}h')
    out = out.replace('{d}', dname(b1)).replace('{b}', bname(b1))
    m = out.split()[0]
    if m in ('LJMP', 'AJMP', 'SJMP'): kind = 'jmp'
    elif m in ('LCALL', 'ACALL'): kind = 'call'
    elif m in ('RET', 'RETI'): kind = 'ret'
    elif m == 'JMP': kind = 'ijmp'
    elif tgt is not None: kind = 'cond'
    return ln, out, tgt, kind

def traverse(mem, entries, lo=0, hi=0x10000):
    seen = {}; work = list(entries); calls = set(); ijmps = set()
    while work:
        a = work.pop()
        while lo <= a < hi and a not in seen:
            ln, txt, tgt, kind = decode(mem, a)
            seen[a] = (ln, txt, tgt, kind)
            if kind == 'call':
                calls.add(tgt)
                if lo <= tgt < hi: work.append(tgt)
            elif kind == 'cond': work.append(tgt)
            elif kind == 'jmp':
                if lo <= tgt < hi: work.append(tgt)
                else: calls.add(tgt)
                break
            elif kind in ('ret',): break
            elif kind == 'ijmp': ijmps.add(a); break
            a += ln
    return seen, calls, ijmps

def load(path, org=0xC000):
    d = open(path, 'rb').read(); mem = bytearray(0x10000); mem[org:org+len(d)] = d
    return mem, d

def listing(mem, seen):
    out = []
    for a in sorted(seen):
        ln = seen[a][0]
        out.append(f'{a:04X}  {mem[a:a+ln].hex(" "):9s} {seen[a][1]}')
    return out

if __name__ == '__main__':
    mem, d = load(sys.argv[1])
    ent = [int(x, 16) for x in sys.argv[2:]]
    seen, calls, ij = traverse(mem, ent, 0xC000, 0xC000 + len(d))
    print('\n'.join(listing(mem, seen)))
