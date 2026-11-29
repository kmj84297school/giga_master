"""사실 표(work/gen/<단원>.json)로 문제를 만든다 → work/qsrc/<번호>g.json

표 하나(table)는 같은 종류의 이름(나라, 시대, 특징 …)과 그 사실들로 이루어진다.
  {"key": "food", "topic": "다른 나라의 식생활 문화", "ask": "다음 설명에 해당하는 나라는?",
   "tpl": "{name}{eun} {fact}",          # <보기> 문장 모양. {name}에는 / {fact} – {name} 등
   "why": "{true}에 대한 설명이에요",       # 틀린 문장의 해설
   "kind": "desc" | "pair",              # 조합형 발문: 설명으로 옳은 것 / 바르게 짝지은 것
   "ev_all": [...], "extras": [...],     # 모든 문제에 붙일 근거, 해당 찾기 오답용 이름
   "ident": true, "combos": 8,           # 해당 찾기 문제를 만들지, 조합형을 몇 개 만들지
   "avoid": [["인도", "태국"]],           # 서로 사실을 바꿔 넣지 않을 이름 쌍(헷갈릴 수 있는 것)
   "rows": [{"name": "프랑스", "facts": [["사실 문장", ["근거 id"], "noswap|noident"], …]}],
   "tf": [{"ev": [...], "t": ["옳은 문장", …], "f": [["틀린 문장", "고친 설명"], …]}]}

만드는 문제
  - 해당 찾기(t: correct): 사실 하나를 보여 주고 이름을 고른다(오답은 같은 표의 다른 이름).
  - ㄱㄴㄷㄹ 조합(t: combo, 심화): 옳은 문장과 바꿔 넣은 틀린 문장을 섞어 4개를 내고,
    선지는 ㄱ / ㄱ, ㄷ / ㄴ, ㄷ, ㄹ … 처럼 크기가 다른 묶음 5개 — 네 문장을 모두 판단해야 풀린다.
같은 입력이면 늘 같은 문제와 id가 나온다(표마다 고정된 난수).

사용법 (프로젝트 루트에서)
  python -I tools/gen_questions.py
  python -I tools/build_questions.py
  python -I tools/validate.py --coverage
"""
import itertools
import json
import os
import random
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "work", "gen")
QSRC = os.path.join(ROOT, "work", "qsrc")
NUM = {"I": "1", "III": "3", "IV": "4", "V": "5", "VI": "6"}
LET = "ㄱㄴㄷㄹ"


def batchim(word):
    w = re.sub(r"\s*\([^)]*\)\s*$", "", word.strip())
    w = w.rstrip(" .’”\"'」")
    ch = w[-1]
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28 != 0
    if ch.isdigit():
        return ch in "013678"
    if ch.isalpha():
        return ch.upper() in "LMNR"
    return False


def eun(w): return "은" if batchim(w) else "는"
def ieyo(w): return "이에요" if batchim(w) else "예요"
def eul(w): return "을" if batchim(w) else "를"


def strip_dot(s):
    return s[:-1] if s.endswith(".") else s


def norm_fact(f):
    if isinstance(f, str):
        return {"x": f, "ev": [], "flags": ""}
    return {"x": f[0], "ev": list(f[1]) if len(f) > 1 else [], "flags": f[2] if len(f) > 2 else ""}


def say(tpl, name, fact):
    fx = strip_dot(fact) if "–" in tpl else fact
    return tpl.format(name=name, fact=fx, eun=eun(name))


def uniq(seq):
    out = []
    for x in seq:
        if x not in out:
            out.append(x)
    return out


def combo_label(sub):
    return ", ".join(LET[i] for i in sorted(sub))


def pick_choices(rng, correct):
    """정답 묶음 + 오답 묶음 4개. 정답과 가까운 묶음을 고르고, 글자마다 판단이 필요하게 한다."""
    allsubs = [frozenset(c) for k in range(1, 5) for c in itertools.combinations(range(4), k)]
    others = [s for s in allsubs if s != correct]
    best = None
    for _ in range(80):
        weights = []
        for s in others:
            d = len(s ^ correct)
            weights.append({1: 3.0, 2: 2.0, 3: 0.6, 4: 0.3}[d])
        pool, w = others[:], weights[:]
        chosen = []
        for _k in range(4):
            i = rng.choices(range(len(pool)), weights=w)[0]
            chosen.append(pool.pop(i)); w.pop(i)
        opts = chosen + [correct]
        ok_letters = all(1 <= sum(1 for o in opts if i in o) <= 4 for i in range(4))
        same_size = sum(1 for o in opts if len(o) == len(correct)) >= 2
        score = ok_letters * 2 + same_size
        if best is None or score > best[0]:
            best = (score, opts)
        if score == 3:
            break
    opts = sorted(best[1], key=lambda s: (len(s), sorted(s)))
    return opts, opts.index(correct) + 1


def build_table(unit, t, existing_stems, used_ids):
    rng = random.Random(f"{unit}-{t['key']}")
    tpl = t.get("tpl", "{name}{eun} {fact}")
    why = t.get("why", "{true}에 대한 설명이에요")
    ev_all = t.get("ev_all", [])
    avoid = {frozenset(p) for p in t.get("avoid", [])}
    rows = [{"name": r["name"], "ev": r.get("ev", []), "facts": [norm_fact(f) for f in r["facts"]]} for r in t.get("rows", [])]
    names = [r["name"] for r in rows]
    out = []

    # 1) 해당 찾기
    if t.get("ident", True) and len(names) + len(t.get("extras", [])) >= 5:
        n = 0
        for r in rows:
            for f in r["facts"]:
                if "noident" in f["flags"] or r["name"] in f["x"]:
                    continue
                if any(f["x"][:18] in s for s in existing_stems):
                    continue
                n += 1
                pool = [x for x in names + t.get("extras", []) if x != r["name"]]
                wrong = rng.sample(pool, 4)
                choices = [r["name"]] + wrong
                rng.shuffle(choices)
                others = [g for g in r["facts"] if g is not f and r["name"] not in g["x"]]
                e = f"{r['name']}{ieyo(r['name'])}."
                if others:
                    g = rng.choice(others)
                    e += " 함께 기억: " + say(tpl, r["name"], g["x"])
                qid = f"{unit}-{t['key']}-i{n:02d}"
                out.append({"id": qid, "t": "correct", "s": f"{t['ask']}\n“{f['x']}”", "c": choices,
                            "a": choices.index(r["name"]) + 1, "e": e,
                            "ev": uniq(f["ev"] + r["ev"] + ev_all)})

    # 2) ㄱㄴㄷㄹ 조합
    trues, falses = [], []
    for r in rows:
        for f in r["facts"]:
            trues.append({"s": say(tpl, r["name"], f["x"]), "ev": f["ev"] + r["ev"], "src": ("m", r["name"], f["x"])})
    for r in rows:
        for o in rows:
            if o is r or frozenset((r["name"], o["name"])) in avoid:
                continue
            for f in o["facts"]:
                if "noswap" in f["flags"] or r["name"] in f["x"] and o["name"] not in f["x"]:
                    continue
                falses.append({"s": say(tpl, r["name"], f["x"]), "ev": f["ev"] + o["ev"],
                               "why": why.format(true=o["name"]), "src": ("m", o["name"], f["x"])})
    for k, e in enumerate(t.get("tf", [])):
        for s in e.get("t", []):
            trues.append({"s": s, "ev": e["ev"], "src": ("t", k, s)})
        for s, w in e.get("f", []):
            falses.append({"s": s, "ev": e["ev"], "why": w, "src": ("t", k, s)})
    if len(trues) < 2 or len(falses) < 2:
        return out
    n_combo = t.get("combos", max(3, min(14, round(len(trues) * 0.6))))
    topic = t["topic"]
    kind = t.get("kind", "desc")
    made = set()
    tries = 0
    c = 0
    while c < n_combo and tries < n_combo * 30:
        tries += 1
        neg = rng.random() < 0.3
        if neg:
            nf = rng.choices([1, 2, 3], weights=[3, 4, 2])[0]
            nt = 4 - nf
        else:
            nt = rng.choices([1, 2, 3, 4], weights=[2, 4, 4, 1])[0]
            nf = 4 - nt
        if nt > len(trues) or nf > len(falses):
            continue
        st_t = rng.sample(trues, nt)
        st_f = rng.sample(falses, nf)
        facts_used = [x["src"][2] for x in st_t + st_f]
        if len(set(facts_used)) < 4 or len({x["s"] for x in st_t + st_f}) < 4:
            continue
        stmts = [(x, True) for x in st_t] + [(x, False) for x in st_f]
        rng.shuffle(stmts)
        key = frozenset(x["s"] for x, _ in stmts)
        if key in made:
            continue
        made.add(key)
        c += 1
        target = frozenset(i for i, (_, tv) in enumerate(stmts) if tv != neg)
        opts, ans = pick_choices(rng, target)
        if kind == "pair":
            stem = f"{topic}{eul(topic)} {'잘못' if neg else '바르게'} 짝지은 것만을 <보기>에서 있는 대로 고른 것은?"
        else:
            stem = f"{topic}에 대한 설명으로 {'옳지 않은' if neg else '옳은'} 것만을 <보기>에서 있는 대로 고른 것은?"
        lab = combo_label(target)
        head = ("옳지 않은" if neg else "옳은") if kind == "desc" else ("잘못 짝지은" if neg else "바르게 짝지은")
        parts = [f"{head} 것은 {lab}이에요."]
        for i, (x, tv) in enumerate(stmts):
            if not tv:
                parts.append(f"{LET[i]}: {x['why']}.")
        out.append({"id": f"{unit}-{t['key']}-c{c:02d}", "t": "combo", "s": stem,
                    "bx": [f"{LET[i]}. {x['s']}" for i, (x, _) in enumerate(stmts)],
                    "c": [combo_label(o) for o in opts], "a": ans, "e": " ".join(parts),
                    "ev": uniq([e for x, _ in stmts for e in x["ev"]] + ev_all), "adv": True})
    return out


def main():
    total = 0
    for unit, num in NUM.items():
        path = os.path.join(GEN, unit + ".json")
        if not os.path.exists(path):
            continue
        tables = json.load(open(path, encoding="utf-8"))
        stems = []
        with open(os.path.join(QSRC, num + ".json"), encoding="utf-8") as f:
            stems = [q["s"] for q in json.load(f)]
        out, used = [], set()
        for t in tables:
            qs = build_table(unit, t, stems, used)
            for q in qs:
                assert q["id"] not in used, q["id"]
                used.add(q["id"])
            out.extend(qs)
        dst = os.path.join(QSRC, num + "g.json")
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write("[\n" + ",\n".join(json.dumps(q, ensure_ascii=False) for q in out) + "\n]\n")
        ni = sum(1 for q in out if q["t"] == "correct")
        print(f"{unit}: 표 {len(tables)}개 → 해당 찾기 {ni}개, ㄱㄴㄷㄹ 조합 {len(out) - ni}개")
        total += len(out)
    print("새로 만든 문제", total)


if __name__ == "__main__":
    main()
