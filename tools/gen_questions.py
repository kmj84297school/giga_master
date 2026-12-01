"""사실 표(work/gen/<단원>.json)로 문제를 만든다 → work/qsrc/<번호>g.json

출제 형식은 같은 선생님의 기출(1학기 2차)을 따른다.
  - 가장 적절한 것 / 적절하지 않은 것: 문장 5개 중 하나만 옳거나 하나만 틀림(바꿔 넣은 낱말 하나가 함정)
  - ㄱㄴㄷ 3문장: 선지는 늘 ① ㄱ ② ㄴ ③ ㄱ, ㄴ ④ ㄴ, ㄷ ⑤ ㄱ, ㄴ, ㄷ
  - ㄱㄴㄷㄹ 4문장(둘만 옳음): 선지는 ① ㄱ, ㄴ ② ㄱ, ㄷ ③ ㄱ, ㄹ ④ ㄴ, ㄷ ⑤ ㄷ, ㄹ
  - ㄱㄴㄷㄹ 4문장(크기가 섞인 선지): 연습용으로 조금
  - 해당 찾기: 사실 하나를 보여 주고 이름을 고른다
틀린 문장은 ① 이름 바꿔 넣기(시대·개월·유형 …), ② 목록 속 하나만 다른 것으로 바꾸기
(“태국 대표 음식: 똠얌꿍, 팟타이, 카오야”), ③ 표에 직접 쓴 틀린 문장(반대말·반만 맞는 말)으로 만든다.

표 모양
  {"key", "topic", "ask", "tpl": "{name}{eun} {fact}", "why": "{true}에 대한 설명이에요",
   "lwhy": "{bad}{beun} {true}의 대표 음식이에요",   # 목록 바꾸기 해설
   "kind": "desc"|"pair", "ev_all", "extras", "ident", "combos", "singles", "avoid",
   "rows": [{"name", "ev", "facts": [["문장({L}은 목록 자리)", [근거], "noswap|noident", [목록]]]}],
   "tf": [{"ev": [...], "t": [옳은 문장], "f": [[틀린 문장, 해설]]}],
   "special": "lovetri"}                                  # 사랑의 삼각형 그림 문제
근거에 파랑 항목이 섞인 문장은 파랑 문제로만 쓴다(빨강 문제는 빨강 문장만).
같은 입력이면 늘 같은 문제와 id가 나온다.

사용법: python -I tools/gen_questions.py → build_questions.py → validate.py --coverage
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
NUM = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6"}
LET = "ㄱㄴㄷㄹ"
K3 = [(0,), (1,), (0, 1), (1, 2), (0, 1, 2)]
K3_LABEL = ["ㄱ", "ㄴ", "ㄱ, ㄴ", "ㄴ, ㄷ", "ㄱ, ㄴ, ㄷ"]
K4P = [(0, 1), (0, 2), (0, 3), (1, 2), (2, 3)]
K4P_LABEL = ["ㄱ, ㄴ", "ㄱ, ㄷ", "ㄱ, ㄹ", "ㄴ, ㄷ", "ㄷ, ㄹ"]
LEVEL = {}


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
def strip_dot(s): return s[:-1] if s.endswith(".") else s
def short(s, n=24): return s if len(s) <= n else s[:n].rstrip() + "…"


def uniq(seq):
    out = []
    for x in seq:
        if x not in out:
            out.append(x)
    return out


def lvl(ev):
    return "blue" if any(LEVEL.get(e) == "blue" for e in ev) else "red"


def norm_fact(f):
    if isinstance(f, str):
        f = [f]
    return {"x": f[0], "ev": list(f[1]) if len(f) > 1 else [], "flags": f[2] if len(f) > 2 else "",
            "L": list(f[3]) if len(f) > 3 and f[3] else None}


def fill(f, L=None):
    return f["x"].replace("{L}", ", ".join(L if L is not None else (f["L"] or [])))


def say(tpl, name, text):
    if "{name}" in text:  # 문장 안에 이름 자리가 따로 있으면 그대로 쓴다(예: "{name}의 예로는 … 등이 있다.")
        return text.replace("{name}", name)
    tx = strip_dot(text) if "–" in tpl else text
    return tpl.format(name=name, fact=tx, eun=eun(name))


def statements(t, rng):
    """표에서 옳은 문장과 틀린 문장을 모두 만든다."""
    tpl = t.get("tpl", "{name}{eun} {fact}")
    why = t.get("why", "{true}에 대한 설명이에요")
    lwhy = t.get("lwhy", "{bad}{beun} {true}에 해당해요")
    ev_all = t.get("ev_all", [])
    avoid = {frozenset(p) for p in t.get("avoid", [])}
    rows = [{"name": r["name"], "ev": r.get("ev", []), "facts": [norm_fact(f) for f in r["facts"]]} for r in t.get("rows", [])]
    trues, falses = [], []

    def mk(s, ev, src, w=None):
        ev = uniq(ev)
        return {"s": s, "ev": ev, "src": src, "why": w, "lvl": lvl(ev + ev_all)}

    for r in rows:
        for f in r["facts"]:
            trues.append(mk(say(tpl, r["name"], fill(f)), f["ev"] + r["ev"], (r["name"], f["x"])))
    # ① 이름 바꿔 넣기
    for r in rows:
        for o in rows:
            if o is r or frozenset((r["name"], o["name"])) in avoid:
                continue
            for f in o["facts"]:
                if "noswap" in f["flags"] or (r["name"] in fill(f) and o["name"] not in fill(f)):
                    continue
                falses.append(mk(say(tpl, r["name"], fill(f)), f["ev"] + o["ev"], (o["name"], f["x"]), why.format(true=o["name"])))
    # ② 목록 속 하나 바꾸기
    for r in rows:
        for f in r["facts"]:
            if not f["L"]:
                continue
            donors = [(o, g) for o in rows if o is not r and frozenset((r["name"], o["name"])) not in avoid
                      for g in o["facts"] if g["L"] and g["x"] == f["x"]]
            if not donors:
                continue
            for _ in range(2):
                o, g = rng.choice(donors)
                bad = rng.choice([x for x in g["L"] if x not in f["L"]] or g["L"])
                L = f["L"][:]
                L[rng.randrange(len(L))] = bad
                falses.append(mk(say(tpl, r["name"], fill(f, L)), f["ev"] + g["ev"] + r["ev"], (r["name"], f["x"]),
                                 lwhy.format(bad=bad, beun=eun(bad), true=o["name"])))
    # ③ 직접 쓴 문장
    for k, e in enumerate(t.get("tf", [])):
        for s in e.get("t", []):
            trues.append(mk(s, e["ev"], ("tf", s)))
        for s, w in e.get("f", []):
            falses.append(mk(s, e["ev"], ("tf", s), w))
    # 같은 문장 하나만
    seen, tt, ff = set(), [], []
    for x in trues:
        if x["s"] not in seen:
            seen.add(x["s"]); tt.append(x)
    for x in falses:
        if x["s"] not in seen:
            seen.add(x["s"]); ff.append(x)
    return rows, tt, ff


def pick(rng, pool, n, used_src):
    cand = [x for x in pool if x["src"] not in used_src]
    if len(cand) < n:
        return None
    out = []
    for _ in range(n):
        c = [x for x in cand if x["src"] not in used_src and x not in out and all(x["src"] != y["src"] for y in out)]
        if not c:
            return None
        x = rng.choice(c)
        out.append(x)
    return out


def near_choices(rng, correct):
    allsubs = [frozenset(c) for k in range(1, 5) for c in itertools.combinations(range(4), k)]
    others = [s for s in allsubs if s != correct]
    best = None
    for _ in range(80):
        w = [{1: 3.0, 2: 2.0, 3: 0.6, 4: 0.3}[len(s ^ correct)] for s in others]
        pool, ww, chosen = others[:], w[:], []
        for _k in range(4):
            i = rng.choices(range(len(pool)), weights=ww)[0]
            chosen.append(pool.pop(i)); ww.pop(i)
        opts = chosen + [correct]
        score = 2 * all(1 <= sum(1 for o in opts if i in o) <= 4 for i in range(4)) + (sum(1 for o in opts if len(o) == len(correct)) >= 2)
        if best is None or score > best[0]:
            best = (score, opts)
        if score == 3:
            break
    opts = sorted(best[1], key=lambda s: (len(s), sorted(s)))
    return [", ".join(LET[i] for i in sorted(o)) for o in opts], opts.index(correct) + 1


def combo_expl(stmts, target, neg, kind):
    lab = ", ".join(LET[i] for i in sorted(target))
    head = {("desc", False): "옳은", ("desc", True): "옳지 않은", ("pair", False): "바르게 짝지은", ("pair", True): "잘못 짝지은"}[(kind, neg)]
    parts = [f"{head} 것은 {lab}이에요."]
    for i, (x, tv) in enumerate(stmts):
        if not tv:
            parts.append(f"{LET[i]}: {x['why']}.")
    return " ".join(parts)


def build_table(unit, t, existing_stems):
    rng = random.Random(f"{unit}-{t['key']}")
    if t.get("special") == "lovetri":
        return lovetri(unit, t, rng)
    if t.get("special") == "lifegraph":
        return lifegraph(unit, t, rng)
    rows, trues, falses = statements(t, rng)
    names = [r["name"] for r in rows]
    tpl = t.get("tpl", "{name}{eun} {fact}")
    topic, kind = t["topic"], t.get("kind", "desc")
    ev_all = t.get("ev_all", [])
    out = []

    # 해당 찾기
    if t.get("ident", True) and len(names) + len(t.get("extras", [])) >= 5:
        n = 0
        for r in rows:
            for f in r["facts"]:
                text = fill(f).replace("{name}", "○○")
                if "noident" in f["flags"] or r["name"] in text or any(text[:18] in s for s in existing_stems):
                    continue
                n += 1
                wrong = rng.sample([x for x in names + t.get("extras", []) if x != r["name"]], 4)
                choices = [r["name"]] + wrong
                rng.shuffle(choices)
                others = [g for g in r["facts"] if g is not f and r["name"] not in fill(g)]
                e = f"{r['name']}{ieyo(r['name'])}."
                if others:
                    e += " 함께 기억: " + say(tpl, r["name"], fill(rng.choice(others)))
                out.append({"id": f"{unit}-{t['key']}-i{n:02d}", "t": "correct", "s": f"{t['ask']}\n“{text}”", "c": choices,
                            "a": choices.index(r["name"]) + 1, "e": e, "ev": uniq(f["ev"] + r["ev"] + ev_all)})

    for level in ("red", "blue"):
        T = [x for x in trues if x["lvl"] == "red" or level == "blue"]
        F = [x for x in falses if x["lvl"] == "red" or level == "blue"]
        has_blue = any(x["lvl"] == "blue" for x in trues + falses)
        if level == "blue" and not has_blue:
            break
        need_blue = level == "blue"
        tag = "" if level == "red" else "b"

        def ok_blue(st):
            return not need_blue or any(x["lvl"] == "blue" for x in st)

        # 가장 적절한 것 / 적절하지 않은 것 (문장 5개)
        all_blue = not any(x["lvl"] == "red" for x in trues + falses)  # 파랑뿐인 표는 파랑 차례에 원래 개수만큼 만든다
        main_pass = level == "red" or all_blue
        n_single = t.get("singles", max(2, min(12, round(len(T) * 0.45)))) if main_pass else t.get("blue_singles", 2)
        made, c, tries = set(), 0, 0
        while c < n_single and tries < n_single * 40:
            tries += 1
            best = (c % 2 == 0)
            nt, nf = (1, 4) if best else (4, 1)
            st_t = pick(rng, T, nt, set())
            if not st_t:
                continue
            st_f = pick(rng, F, nf, {x["src"] for x in st_t})
            if not st_f or not ok_blue(st_t + st_f):
                continue
            key = frozenset(x["s"] for x in st_t + st_f)
            if key in made:
                continue
            made.add(key)
            c += 1
            opts = [(x, True) for x in st_t] + [(x, False) for x in st_f]
            rng.shuffle(opts)
            ans = next(i for i, (_, tv) in enumerate(opts) if tv == best) + 1
            if kind == "pair":
                stem = f"{topic}{eul(topic)} {'바르게' if best else '잘못'} 짝지은 것은?"
            else:
                stem = f"{topic}에 대한 설명으로 {'가장 적절한' if best else '적절하지 않은'} 것은?"
            if best:
                e = f"옳은 것: ‘{short(st_t[0]['s'], 40)}’ / 틀린 것: " + " ".join(f"‘{short(x['s'])}’ → {x['why']}." for x in st_f)
            else:
                e = f"틀린 것: ‘{short(st_f[0]['s'], 40)}’ → {st_f[0]['why']}."
            out.append({"id": f"{unit}-{t['key']}-{tag}s{c:02d}", "t": "correct" if best else "incorrect", "s": stem,
                        "c": [x["s"] for x, _ in opts], "a": ans, "e": e,
                        "ev": uniq([e2 for x, _ in opts for e2 in x["ev"]] + ev_all), "adv": True})

        # ㄱㄴㄷ / ㄱㄴㄷㄹ
        n_combo = t.get("combos", max(3, min(14, round(len(T) * 0.6)))) if main_pass else t.get("blue_combos", 2)
        made, c, tries = set(), 0, 0
        while c < n_combo and tries < n_combo * 40:
            tries += 1
            r = rng.random()
            fmt = "k3" if r < 0.6 else ("k4p" if r < 0.85 else "k4v")
            neg = fmt == "k4v" and rng.random() < 0.35
            if fmt == "k3":
                target = rng.choice(K3); n = 3
            elif fmt == "k4p":
                target = rng.choice(K4P); n = 4
            else:
                n = 4
                k = rng.choices([1, 2, 3, 4], weights=[2, 4, 4, 1])[0]
                target = tuple(sorted(rng.sample(range(4), k)))
            truth = [(i in target) != neg for i in range(n)]
            st_t = pick(rng, T, sum(truth), set())
            if st_t is None:
                continue
            st_f = pick(rng, F, n - sum(truth), {x["src"] for x in st_t})
            if st_f is None or not ok_blue(st_t + st_f):
                continue
            it_t, it_f = iter(st_t), iter(st_f)
            stmts = [(next(it_t), True) if tv else (next(it_f), False) for tv in truth]
            key = frozenset(x["s"] for x, _ in stmts)
            if key in made:
                continue
            made.add(key)
            c += 1
            if fmt == "k3":
                labels, ans = K3_LABEL, K3.index(target) + 1
            elif fmt == "k4p":
                labels, ans = K4P_LABEL, K4P.index(target) + 1
            else:
                labels, ans = near_choices(rng, frozenset(target))
            if kind == "pair":
                stem = f"{topic}{eul(topic)} {'잘못' if neg else '바르게'} 짝지은 것만을 <보기>에서 있는 대로 고른 것은?"
            else:
                stem = f"{topic}에 대한 설명으로 {'옳지 않은' if neg else '옳은'} 것만을 <보기>에서 있는 대로 고른 것은?"
            if fmt == "k4p":
                stem = stem.replace("있는 대로 고른", "고른")
            out.append({"id": f"{unit}-{t['key']}-{tag}c{c:02d}", "t": "combo", "s": stem,
                        "bx": [f"{LET[i]}. {x['s']}" for i, (x, _) in enumerate(stmts)],
                        "c": labels, "a": ans, "e": combo_expl(stmts, target, neg, kind),
                        "ev": uniq([e2 for x, _ in stmts for e2 in x["ev"]] + ev_all), "adv": True})
    return out


ELEM = {"친밀감": "정서적 요소", "열정": "동기 유발적 요소", "헌신": "인지적 요소"}
PAIR = {frozenset(("친밀감", "열정")): "낭만적 사랑", frozenset(("친밀감", "헌신")): "우애적 사랑", frozenset(("열정", "헌신")): "허구적 사랑"}
SINGLE = {"친밀감": "우정", "열정": "도취성 사랑", "헌신": "공허한 사랑"}


def lovetri(unit, t, rng):
    """스턴버그 사랑의 삼각형: 두 변의 사랑 유형으로 꼭짓점(요소)을 추론하는 그림 문제(기출 13번 유형)."""
    out = []
    ev = ["tb-088-04", "tb-088-05", "tb-088-01"]
    edges = [("A", "B"), ("B", "C"), ("C", "A")]
    for n in range(1, t.get("count", 10) + 1):
        elems = rng.sample(list(ELEM), 3)
        v = dict(zip("ABC", elems))
        hide = rng.randrange(3)
        lab = {}
        for i, (p, q) in enumerate(edges):
            lab[p + q] = "(가)" if i == hide else PAIR[frozenset((v[p], v[q]))]
        hp, hq = edges[hide]
        ga = PAIR[frozenset((v[hp], v[hq]))]
        shown = [(p, q) for i, (p, q) in enumerate(edges) if i != hide]
        common = (set(shown[0]) & set(shown[1])).pop()
        # 후보 문장
        T, F = [], []
        for X in "ABC":
            T.append(f"{X}는 {v[X]}으로 {ELEM[v[X]]}이다.")
            wrong = rng.choice([e for e in ELEM if e != v[X]])
            F.append((f"{X}는 {wrong}으로 {ELEM[wrong]}이다.", f"{X}는 {v[X]}이에요"))
            F.append((f"{X}는 {v[X]}으로 {ELEM[rng.choice([e for e in ELEM if e != v[X]])]}이다.", f"{v[X]}은 {ELEM[v[X]]}예요"))
        T.append(f"(가)는 {v[hp]}과 {v[hq]}이 결합된 {ga}이다.".replace("친밀감과", "친밀감과").replace("열정과", "열정과"))
        wrong_type = rng.choice([x for x in list(PAIR.values()) + ["도취성 사랑", "성숙한 사랑"] if x != ga])
        F.append((f"(가)는 {v[hp]}과 {v[hq]}이 결합된 {wrong_type}이다.", f"{v[hp]}+{v[hq]}은 {ga}이에요"))
        X = rng.choice("ABC")
        T.append(f"{X}만 있는 사랑은 {SINGLE[v[X]]}이다.")
        F.append((f"{X}만 있는 사랑은 {SINGLE[rng.choice([e for e in ELEM if e != v[X]])]}이다.", f"{v[X]}만 있으면 {SINGLE[v[X]]}이에요"))
        T.append("A, B, C가 모두 결합되어 조화를 이루면 성숙한 사랑이 된다.")
        target = rng.choice(K3)
        st = []
        tpool, fpool = T[:], F[:]
        rng.shuffle(tpool); rng.shuffle(fpool)
        for i in range(3):
            if i in target:
                st.append((tpool.pop(), True, None))
            else:
                s, w = fpool.pop()
                st.append((s, False, w))
        # 같은 꼭짓점에 대한 옳은 문장과 틀린 문장이 함께 나오지 않게(문장 맨 앞 글자로 거른다)
        heads = [s[0] for s, _, _ in st]
        if len(set(h for h in heads if h in "ABC")) < sum(1 for h in heads if h in "ABC"):
            continue
        expl = (f"이름이 적힌 두 변에 모두 닿아 있는 꼭짓점 {common}가 두 사랑에 공통으로 들어 있는 요소예요. "
                f"그래서 A는 {v['A']}, B는 {v['B']}, C는 {v['C']}이고, (가)는 {v[hp]}+{v[hq]}인 {ga}{ieyo(ga)}. "
                f"정답은 {K3_LABEL[K3.index(target)]}이에요." + "".join(f" {LET[i]}: {w}." for i, (_, tv, w) in enumerate(st) if not tv))
        out.append({"id": f"{unit}-lovetri-{n:02d}", "t": "combo",
                    "s": "그림은 스턴버그의 사랑의 삼각형을 나타낸 것이다. 사랑의 요소와 유형에 대한 설명으로 옳은 것만을 <보기>에서 있는 대로 고른 것은?",
                    "fig": {"type": "tri", "edges": lab},
                    "bx": [f"{LET[i]}. {s}" for i, (s, _, _) in enumerate(st)],
                    "c": K3_LABEL, "a": K3.index(target) + 1, "e": expl, "ev": ev, "adv": True})
    return out


LG_T = [
    "결혼 준비기의 주요 재무 목표는 결혼 자금과 주택 마련 대출이다.",
    "가정 형성기의 주요 재무 목표는 저축이다.",
    "자녀 교육기 후기에는 주택 확장, 자녀 교육과 함께 은퇴 준비가 재무 목표가 된다.",
    "노후기의 주요 재무 목표는 노후 생활과 의료비이다.",
    "자녀 독립기에는 주택 축소, 건강 관리, 자녀 독립 지원이 재무 목표가 된다.",
    "수입 곡선과 지출 곡선이 다시 만나는 후기 자녀 교육기에 경제적 정년이 발생한다.",
    "자녀 독립기와 노후기에는 지출이 수입보다 많다.",
    "가정 형성기부터 자녀 교육기 전기까지는 수입이 지출보다 많다.",
]
LG_F = [
    ("결혼 준비기의 주요 재무 목표는 결혼 자금과 의료비이다.", "의료비는 노후기의 재무 목표예요"),
    ("가정 형성기의 주요 재무 목표는 은퇴 준비이다.", "가정 형성기는 저축, 은퇴 준비는 자녀 교육기 후기예요"),
    ("경제적 정년은 자녀 독립기에 발생한다.", "경제적 정년은 후기 자녀 교육기에 발생해요(필기)"),
    ("노후기에는 수입이 지출보다 많아 저축을 늘리기 쉽다.", "노후기에는 지출이 수입보다 많아요"),
    ("자녀 양육기의 주요 재무 목표는 주택 축소와 건강 관리이다.", "그것은 자녀 독립기의 재무 목표예요"),
    ("가정 형성기에는 지출이 수입보다 많으므로 대출을 늘려야 한다.", "가정 형성기에는 수입이 지출보다 많고 목표는 저축이에요"),
]


def lifegraph(unit, t, rng):
    """가족생활 주기별 수입·지출 그래프 문제(기출 9번 유형)."""
    ev = ["tb-061-02", "tb-061-03"]
    fig = {"type": "lifecycle"}
    head = "그림은 가족생활 주기별 수입과 지출을 나타낸 것이다. "
    out = []
    for n in range(1, t.get("count", 8) + 1):
        target = rng.choice(K3)
        tp, fp = rng.sample(LG_T, 3), rng.sample(LG_F, 3)
        st = [(tp.pop(), True, None) if i in target else (*fp.pop(), False) for i in range(3)]
        st = [(a, b, c) if len((a, b, c)) == 3 and isinstance(b, bool) else (a, False, b) for a, b, c in st]
        expl = f"정답은 {K3_LABEL[K3.index(target)]}이에요." + "".join(f" {LET[i]}: {w}." for i, (_, tv, w) in enumerate(st) if not tv)
        out.append({"id": f"{unit}-lifegraph-c{n:02d}", "t": "combo", "s": head + "이에 대한 설명으로 옳은 것만을 <보기>에서 있는 대로 고른 것은?",
                    "fig": fig, "bx": [f"{LET[i]}. {s}" for i, (s, _, _) in enumerate(st)], "c": K3_LABEL, "a": K3.index(target) + 1,
                    "e": expl, "ev": ev, "adv": True})
    for n in range(1, t.get("count", 8) // 2 + 1):
        best = n % 2 == 1
        if best:
            right = rng.choice(LG_T); wrong = rng.sample(LG_F, 4)
            opts = [(right, True, "")] + [(s, False, w) for s, w in wrong]
        else:
            right = rng.sample(LG_T, 4); w1 = rng.choice(LG_F)
            opts = [(s, True, "") for s in right] + [(w1[0], False, w1[1])]
        rng.shuffle(opts)
        ans = next(i for i, (_, tv, _) in enumerate(opts) if tv == best) + 1
        if best:
            e = f"옳은 것: ‘{right}’ / 틀린 것: " + " ".join(f"‘{short(s)}’ → {w}." for s, tv, w in opts if not tv)
        else:
            e = f"틀린 것: ‘{w1[0]}’ → {w1[1]}."
        out.append({"id": f"{unit}-lifegraph-s{n:02d}", "t": "correct" if best else "incorrect",
                    "s": head + f"가족생활 주기에 따른 수입과 지출의 특징에 대한 설명으로 {'가장 적절한' if best else '적절하지 않은'} 것은?",
                    "fig": fig, "c": [s for s, _, _ in opts], "a": ans, "e": e, "ev": ev, "adv": True})
    return out


def main():
    for it in json.load(open(os.path.join(ROOT, "data", "items.json"), encoding="utf-8")):
        LEVEL[it["id"]] = it["level"]
    total = 0
    for unit, num in NUM.items():
        path = os.path.join(GEN, unit + ".json")
        if not os.path.exists(path):
            continue
        tables = json.load(open(path, encoding="utf-8"))
        with open(os.path.join(QSRC, num + ".json"), encoding="utf-8") as f:
            stems = [q["s"] for q in json.load(f)]
        out, used = [], set()
        for t in tables:
            for q in build_table(unit, t, stems):
                assert q["id"] not in used, q["id"]
                missing = [e for e in q["ev"] if e not in LEVEL]
                assert not missing, (q["id"], missing)
                used.add(q["id"])
                out.append(q)
        with open(os.path.join(QSRC, num + "g.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write("[\n" + ",\n".join(json.dumps(q, ensure_ascii=False) for q in out) + "\n]\n")
        cnt = {}
        for q in out:
            k = "해당 찾기" if q["id"].split("-")[-1].startswith("i") else ("그림" if "fig" in q else ("ㄱㄴㄷ 조합" if q["t"] == "combo" else "가장 적절/적절하지 않은"))
            cnt[k] = cnt.get(k, 0) + 1
        print(f"{unit}: 표 {len(tables)}개 →", ", ".join(f"{k} {v}" for k, v in cnt.items()))
        total += len(out)
    print("새로 만든 문제", total)


if __name__ == "__main__":
    main()
