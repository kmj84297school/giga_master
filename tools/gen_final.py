"""시험 직전 대비 300문제(단원당 50문제)를 만든다.

원본: work/final/<단원>.json
  {"unit": "I", "topics": [{"name": "...", "about": "발문에 넣을 말",
     "e": [[참 문장, [거짓 문장 또는 [거짓 문장, 해설]], [근거 id]], ...]}]}
  - 참 문장: 빨간펜 문장을 그대로(또는 거의 그대로) 옮긴 것
  - 거짓 문장: 참 문장에서 '한 군데만' 바꾼 것(낱말·시기·나라·숫자·방향 등)
    → 기출에서 변별력을 만든 방식 그대로

단원마다 50문제 = 기존 제시문·그림 문제("include": [id…]) + 새 그림 문제("fig" 주제) + 문장 문제.
  문장 문제는 처음 만든 50개(적절하지 않은 것 15 · 가장 적절한 것 10 · ㄱㄴㄷ 17 · ㄱㄴㄷㄹ 8)를
  같은 순서로 만든 뒤 앞에서부터 남은 수만큼만 쓴다 → 이미 푼 문제의 id·내용이 바뀌지 않는다.
  그림 주제: {"fig": {"type": …}, "lead": "그림은 …이다.", "count": {"k3": 2, "notfit": 2, "best": 1}, "e": […]}
해설은 바뀐 낱말을 자동으로 찾아 "‘절편’이 아니라 ‘증편’이에요."처럼 쓴다.

출력: work/qsrc/<번호>f.json (raw에 "final": true, "adv": true)

사용법 (프로젝트 루트에서)
  python -I tools/gen_final.py
  python -I tools/build_questions.py
"""
import difflib
import json
import os
import random
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "work", "final")
OUT = os.path.join(ROOT, "work", "qsrc")
NUM = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6"}
PER_UNIT = {"notfit": 15, "best": 10, "k3": 17, "k4p": 8}
K3_CHOICES = ["ㄱ", "ㄴ", "ㄱ, ㄴ", "ㄴ, ㄷ", "ㄱ, ㄴ, ㄷ"]
K3_TRUE = [(0,), (1,), (0, 1), (1, 2), (0, 1, 2)]
K4_CHOICES = ["ㄱ, ㄴ", "ㄱ, ㄷ", "ㄱ, ㄹ", "ㄴ, ㄷ", "ㄷ, ㄹ"]
K4_TRUE = [(0, 1), (0, 2), (0, 3), (1, 2), (2, 3)]
LET = "ㄱㄴㄷㄹ"


# ── 한국어 조사 ──────────────────────────────────────────────
def batchim(word):
    """마지막 글자에 받침이 있는가(숫자·영문 포함 대략 판정)."""
    word = word.strip()
    if word.endswith(")") and "(" in word:  # ‘흥미로운 점(Interesting)’ → ‘점’으로 판정
        word = word[: word.rindex("(")] or word
    if word.endswith(("°", "mm", "cm", "km")):  # 도, 밀리미터…
        return False
    for ch in reversed(word):
        if "가" <= ch <= "힣":
            return (ord(ch) - 0xAC00) % 28 != 0
        if ch in "ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ":  # 기역·니은·디귿… 모두 받침 있음
            return True
        if ch.isdigit():
            return ch in "013678"
        if ch.isascii() and ch.isalpha():
            return ch.lower() in "lmnr"
    return False


def ida(word):  # ~이에요 / ~예요
    return "이에요" if batchim(word) else "예요"


def iga(word):  # ~이 / ~가
    return "이" if batchim(word) else "가"


# ── 바뀐 곳 찾기 ──────────────────────────────────────────────
def clean(s):
    return s.strip(" .,")


# 양쪽 끝에 같은 조사가 붙어 있으면 떼어 낸다: ‘장국상이라고’ → ‘장국상’
JOSA = [("이다",), ("이라고", "라고"), ("에서는",), ("에서",), ("에는",), ("으로", "로"), ("에",),
        ("은", "는"), ("을", "를"), ("의",), ("과", "와"), ("이", "가")]
VERB_END = set("있없높낮많적좋크작넓좁길짧하되같")  # ‘있는’, ‘높은’의 ‘는/은’은 떼지 않는다


def strip_josa(a, b):
    for grp in JOSA:
        pa = next((p for p in grp if a.endswith(p) and len(a) > len(p)), None)
        pb = next((p for p in grp if b.endswith(p) and len(b) > len(p)), None)
        if pa and pb:
            sa, sb = a[: -len(pa)], b[: -len(pb)]
            if grp == ("은", "는") and (sa[-1] in VERB_END or sb[-1] in VERB_END):
                return a, b
            return sa, sb
    return a, b


def diff_note(false, true):
    """거짓 문장과 참 문장의 차이를 짧은 해설로. 너무 복잡하면 None."""
    ft, tt = false.split(" "), true.split(" ")
    ops = [o for o in difflib.SequenceMatcher(None, ft, tt, autojunk=False).get_opcodes() if o[0] != "equal"]
    if not ops:
        return None
    # 가까이 붙은 변경(끼워 넣기·빼기 포함)은 한 덩어리로 묶는다
    groups = [list(ops[0][1:])]
    for _, i1, i2, j1, j2 in ops[1:]:
        g = groups[-1]
        if i1 - g[1] <= 1 and j1 - g[3] <= 1:
            g[1], g[3] = i2, j2
        else:
            groups.append([i1, i2, j1, j2])
    if len(groups) > 2:
        return None
    parts = []
    for i1, i2, j1, j2 in groups:
        a, b = clean(" ".join(ft[i1:i2])), clean(" ".join(tt[j1:j2]))
        if not a or not b or (i2 - i1) + (j2 - j1) > 10:
            return None
        a, b = strip_josa(a, b)
        # ‘1’ → ‘2’처럼 한 글자만 남으면 앞 낱말을 붙인다: ‘레벨 1’ → ‘레벨 2’
        if min(len(a), len(b)) <= 1 and i1 > 0 and j1 > 0 and ft[i1 - 1] == tt[j1 - 1] \
                and any(c.isalnum() for c in ft[i1 - 1]):
            prev = clean(ft[i1 - 1])
            a, b = f"{prev} {a}", f"{prev} {b}"
        parts.append((a, b))
    if len(parts) == 1:
        a, b = parts[0]
        return f"‘{a}’{iga(a)} 아니라 ‘{b}’{ida(b)}."
    return " ".join(f"‘{a}’ → ‘{b}’," for a, b in parts).rstrip(",") + "."


def short_fix(false, true, note):
    """해설 한 토막: 직접 쓴 해설 > 자동 비교 > 바른 문장."""
    if note:
        return note
    d = diff_note(false, true)
    return d if d else f"바른 문장: {true}"


# ── 데이터 읽기 ──────────────────────────────────────────────
def load_unit(path, items):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    topics, problems = [], []
    all_true = set()
    for ti, t in enumerate(d["topics"]):
        ents = []
        for ei, (tru, falses, ev) in enumerate(t["e"]):
            fs = []
            for v in falses:
                text, note = (v, None) if isinstance(v, str) else (v[0], v[1])
                if text == tru:
                    problems.append(f"{t['name']}: 거짓 문장이 참 문장과 같음 — {text}")
                fs.append((text, note))
                if not note and not diff_note(text, tru):
                    problems.append(f"(해설 확인) {t['name']}: 자동 비교가 어려워 바른 문장을 보여 줌 — {text}")
            for e in ev:
                if e not in items:
                    problems.append(f"{t['name']}: 없는 근거 {e}")
                elif items[e]["level"] != "red":
                    problems.append(f"{t['name']}: 빨강이 아닌 근거 {e}")
            ents.append({"id": f"{ti}-{ei}", "t": tru, "f": fs, "ev": ev})
            all_true.add(tru)
        topics.append({"name": t["name"], "about": t["about"], "e": ents,
                       "fig": t.get("fig"), "lead": t.get("lead", ""), "count": t.get("count")})
    for t in topics:
        for e in t["e"]:
            for text, _ in e["f"]:
                if text in all_true:
                    problems.append(f"{t['name']}: 거짓 문장이 다른 참 문장과 같음 — {text}")
    return d["unit"], topics, d.get("include", []), problems


def scaled(n):
    """일반 문제 n개를 15:10:17:8 비율로 나눈다(최대 잉여법)."""
    tot = sum(PER_UNIT.values())
    raw = {k: v * n / tot for k, v in PER_UNIT.items()}
    out = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[: n - sum(out.values())]:
        out[k] += 1
    return out


# ── 고르기 ──────────────────────────────────────────────────
class Picker:
    def __init__(self, rng):
        self.rng = rng
        self.use_t, self.use_fe, self.use_fv = {}, {}, {}

    def trues(self, topic, n, exclude):
        c = [e for e in topic["e"] if e["id"] not in exclude]
        c.sort(key=lambda e: (self.use_t.get(e["id"], 0) + self.use_fe.get(e["id"], 0), self.rng.random()))
        out = c[:n]
        for e in out:
            self.use_t[e["id"]] = self.use_t.get(e["id"], 0) + 1
        return [(e, None) for e in out]

    def falses(self, topic, n, exclude):
        c = [e for e in topic["e"] if e["f"] and e["id"] not in exclude]
        c.sort(key=lambda e: (self.use_fe.get(e["id"], 0), self.use_t.get(e["id"], 0), self.rng.random()))
        out = []
        for e in c[:n]:
            vs = sorted(range(len(e["f"])), key=lambda i: (self.use_fv.get((e["id"], i), 0), self.rng.random()))
            vi = vs[0]
            self.use_fe[e["id"]] = self.use_fe.get(e["id"], 0) + 1
            self.use_fv[(e["id"], vi)] = self.use_fv.get((e["id"], vi), 0) + 1
            out.append((e, vi))
        return out


def feasible(topic, kind, n_true=0, n_false=0):
    ne = len(topic["e"])
    nf = sum(1 for e in topic["e"] if e["f"])
    if kind == "notfit":
        return nf >= 1 and ne >= 5
    if kind == "best":
        return nf >= 4 and ne >= 5
    if kind == "k3":
        return nf >= n_false and ne >= 3
    return nf >= 2 and ne >= 4


def ev_of(chosen):
    ev = []
    for e, _ in chosen:
        for x in e["ev"]:
            if x not in ev:
                ev.append(x)
    return ev


def stmt(e, vi):
    return e["t"] if vi is None else e["f"][vi][0]


def fix_of(e, vi):
    text, note = e["f"][vi]
    return short_fix(text, e["t"], note)


def build_unit(unit, topics, rng):
    picker = Picker(rng)
    kinds = [k for k, n in PER_UNIT.items() for _ in range(n)]
    rng.shuffle(kinds)
    k3_pat = [i % 5 for i in range(PER_UNIT["k3"])]
    rng.shuffle(k3_pat)
    k4_pat = [i % 5 for i in range(PER_UNIT["k4p"])]
    rng.shuffle(k4_pat)
    pos_nf = [i % 5 for i in range(PER_UNIT["notfit"])]
    rng.shuffle(pos_nf)
    pos_b = [i % 5 for i in range(PER_UNIT["best"])]
    rng.shuffle(pos_b)

    total = sum(len(t["e"]) for t in topics)
    target = {t["name"]: 50 * len(t["e"]) / total for t in topics}
    assigned = {t["name"]: 0 for t in topics}
    seen, out = set(), []

    for n, kind in enumerate(kinds, 1):
        n_t = n_f = 0
        if kind == "k3":
            pat = K3_TRUE[k3_pat.pop()]
            n_t, n_f = len(pat), 3 - len(pat)
        elif kind == "k4p":
            pat = K4_TRUE[k4_pat.pop()]
        elif kind == "notfit":
            pat = pos_nf.pop()
        else:
            pat = pos_b.pop()
        cand = [t for t in topics if feasible(t, kind, n_t, n_f)]
        cand.sort(key=lambda t: (assigned[t["name"]] - target[t["name"]], rng.random()))
        for attempt in range(30):
            topic = cand[0] if attempt < 10 else rng.choice(cand)
            q = make_q(unit, n, kind, topic, picker, pat, rng)
            sig = frozenset(q["c"] + q.get("bx", []))
            if sig not in seen:
                break
        seen.add(sig)
        assigned[topic["name"]] += 1
        out.append(q)
    return out, picker


def build_fig(unit, figtopics, rng):
    """그림 주제: 주제마다 정한 수만큼(count) 만들고, 발문 앞에 그림 설명(lead)을 붙인다."""
    picker = Picker(rng)
    out, seen = [], set()
    for t in figtopics:
        jobs = [k for k, n in t["count"].items() for _ in range(n)]
        k3 = [K3_TRUE[i % 5] for i in range(t["count"].get("k3", 0))]
        k4 = [K4_TRUE[i % 5] for i in range(t["count"].get("k4p", 0))]
        rng.shuffle(k3)
        rng.shuffle(k4)
        for kind in jobs:
            pat = k3.pop() if kind == "k3" else k4.pop() if kind == "k4p" else rng.randrange(5)
            for _ in range(30):
                q = make_q(unit, len(out) + 1, kind, t, picker, pat, rng)
                sig = frozenset(q["c"] + q.get("bx", []))
                if sig not in seen:
                    break
            seen.add(sig)
            q["id"] = f"{unit}-FG{len(out) + 1:02d}"
            q["s"] = f"{t['lead']} {q['s']}"
            q["fig"] = t["fig"]
            out.append(q)
    return out, picker


def make_q(unit, n, kind, topic, picker, pat, rng):
    about = topic["about"]
    qid = f"{unit}-F{n:02d}"
    if kind == "notfit":
        f = picker.falses(topic, 1, set())
        t = picker.trues(topic, 4, {f[0][0]["id"]})
        rng.shuffle(t)
        pos = pat
        chosen = t[:pos] + f + t[pos:]
        e, vi = f[0]
        fix = fix_of(e, vi)
        tail = "" if fix.startswith("바른 문장") else f" 바른 문장: {e['t']}"
        return {
            "id": qid, "t": "incorrect", "final": True, "adv": True,
            "s": f"{about}에 대한 설명으로 적절하지 않은 것은?",
            "c": [stmt(*x) for x in chosen], "a": pos + 1,
            "e": f"적절하지 않은 것: “{stmt(e, vi)}” — {fix}{tail}",
            "ev": ev_of(chosen),
        }
    if kind == "best":
        f = picker.falses(topic, 4, set())
        t = picker.trues(topic, 1, {x[0]["id"] for x in f})
        rng.shuffle(f)
        pos = pat
        chosen = f[:pos] + t + f[pos:]
        fixes = " / ".join(fix_of(e, vi) for e, vi in f)
        return {
            "id": qid, "t": "correct", "final": True, "adv": True,
            "s": f"{about}에 대한 설명으로 가장 적절한 것은?",
            "c": [stmt(*x) for x in chosen], "a": pos + 1,
            "e": f"적절한 것: “{t[0][0]['t']}” 나머지의 틀린 곳 — {fixes}",
            "ev": ev_of(chosen),
        }
    if kind == "k3":
        n_t = len(pat)
        f = picker.falses(topic, 3 - n_t, set())
        t = picker.trues(topic, n_t, {x[0]["id"] for x in f})
        rng.shuffle(t)
        rng.shuffle(f)
        boxes, ti, fi = [], 0, 0
        for i in range(3):
            if i in pat:
                boxes.append(t[ti]); ti += 1
            else:
                boxes.append(f[fi]); fi += 1
        ans = K3_TRUE.index(tuple(pat)) + 1
        return combo_q(qid, about, boxes, K3_CHOICES, ans, "있는 대로 ")
    # k4p
    f = picker.falses(topic, 2, set())
    t = picker.trues(topic, 2, {x[0]["id"] for x in f})
    rng.shuffle(t)
    rng.shuffle(f)
    boxes, ti, fi = [], 0, 0
    for i in range(4):
        if i in pat:
            boxes.append(t[ti]); ti += 1
        else:
            boxes.append(f[fi]); fi += 1
    ans = K4_TRUE.index(pat) + 1
    return combo_q(qid, about, boxes, K4_CHOICES, ans, "")


def combo_q(qid, about, boxes, choices, ans, mode):
    right = [LET[i] for i, (e, vi) in enumerate(boxes) if vi is None]
    wrong = [(LET[i], e, vi) for i, (e, vi) in enumerate(boxes) if vi is not None]
    head = ", ".join(right)
    if not wrong:
        expl = f"{head} 모두 옳은 문장이에요."
    else:
        expl = f"옳은 것은 {head}{ida(head)}. " + " ".join(f"{L}: {fix_of(e, vi)}" for L, e, vi in wrong)
    return {
        "id": qid, "t": "combo", "final": True, "adv": True,
        "s": f"{about}에 대한 설명으로 옳은 것만을 <보기>에서 {mode}고른 것은?",
        "bx": [f"{LET[i]}. {stmt(e, vi)}" for i, (e, vi) in enumerate(boxes)],
        "c": choices, "a": ans, "e": expl, "ev": ev_of(boxes),
    }


def main():
    with open(os.path.join(ROOT, "data", "items.json"), encoding="utf-8") as f:
        items = {it["id"]: it for it in json.load(f)}
    # 직전 대비에 그대로 넣을 기존 문제(제시문·그림): work/qsrc의 다른 파일에 있어야 한다
    raw = {}
    for fn in os.listdir(OUT):
        if fn.endswith(".json") and not fn.endswith("f.json"):
            with open(os.path.join(OUT, fn), encoding="utf-8") as f:
                for r in json.load(f):
                    raw[r["id"]] = r
    grand = 0
    for unit in ["I", "II", "III", "IV", "V", "VI"]:
        path = os.path.join(SRC, f"{unit}.json")
        if not os.path.exists(path):
            print(f"{unit}: 원본 없음")
            continue
        u, topics, include, problems = load_unit(path, items)
        general = [t for t in topics if not t["fig"]]
        figtopics = [t for t in topics if t["fig"]]
        for qid in include:
            r = raw.get(qid)
            if not r:
                problems.append(f"넣을 문제 없음: {qid}")
            elif any(items.get(e, {}).get("level") != "red" for e in r["ev"]):
                problems.append(f"넣을 문제에 빨강이 아닌 근거: {qid}")
        figqs, _ = build_fig(u, figtopics, random.Random(f"final-fig-{unit}-v1"))
        keep = 50 - len(include) - len(figqs)
        # 일반 문제는 처음과 똑같이 50개를 만든 뒤 앞에서부터 keep개만 둔다 → 이미 푼 문제의 id·내용이 그대로
        qs, _ = build_unit(u, general, random.Random(f"final-{unit}-v1"))
        qs = qs[:keep] + figqs
        with open(os.path.join(OUT, f"{NUM[u]}f.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(qs, f, ensure_ascii=False, indent=1)
            f.write("\n")
        total = len(qs) + len(include)
        grand += total
        texts = {x for q in qs for x in q["c"] + [b[3:] for b in q.get("bx", [])]}
        ents = [e for t in topics for e in t["e"]]
        unused = [e["t"] for e in ents if e["t"] not in texts and not any(v[0] in texts for v in e["f"])]
        red = {i for i, it in items.items() if it["level"] == "red" and it["unit"].split(".")[0] == u}
        cov = ({x for q in qs for x in q["ev"]} | {x for i in include if i in raw for x in raw[i]["ev"]}) & red
        kinds = {}
        for q in qs:
            k = q["t"] if q["t"] != "combo" else ("k4" if len(q["bx"]) == 4 else "k3")
            kinds[k] = kinds.get(k, 0) + 1
        print(f"{u}: {total}문제 = 새로 만든 {len(qs) - len(figqs)} + 그림 {len(figqs)} + 기존 제시문·그림 {len(include)} "
              f"{kinds} · 빨강 {len(cov)}/{len(red)} 포함 · 안 쓰인 문장 {len(unused)}")
        for p in problems:
            print("  ", p)
    print(f"합계 {grand}문제")


if __name__ == "__main__":
    main()
