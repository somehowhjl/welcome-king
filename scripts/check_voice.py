# -*- coding: utf-8 -*-
"""
台词按人物提取与声线体检（辅助人工审稿，不能替代人工）

用法：
  python scripts/check_voice.py chapters/第一卷/第012章-午夜戏院1.md
  python scripts/check_voice.py <file> --speaker 红      # 只看某人的台词

输出：
  1. 每个说话人的台词清单（行号 + 内容）——用来做"遮名测试"和"成长格"人工核对
  2. 规则化体检：长度超限 / 书面连接词 / 称呼禁区 / 台词里出现设定标签词 / PPT 式编号
规则与 bible/人物声线与成长档案.md 同步。
说话人识别是启发式的（引号前后最近的人名），标「（未标注）」的需人工判断。
"""
import re
import sys
import argparse
from pathlib import Path

SPEAKERS = ["陈序", "钟晚", "红", "郑敏", "赵永强", "沈青", "柳妈", "严院长", "老吴头",
            "白姐", "丑角", "老武生", "林致远", "小丑"]

# 每个人单句台词建议上限（汉字数），超出提示"是否一口气讲太多/是否符合声线或状态"
MAX_LEN = {"陈序": 40, "赵永强": 45, "郑敏": 45, "钟晚": 70, "红": 85, "沈青": 60, "柳妈": 60}

BOOKISH = ["首先", "其次", "再次", "综上", "因此", "然而", "此外", "与此同时", "换言之", "不难发现", "总而言之", "由此可见"]
BAD_ADDRESS_FOR_HONG = ["大叔", "大哥", "大姐", "大爷", "兄弟", "老哥", "小兄弟", "小伙子", "老弟"]
LABEL_WORDS = ["懒散", "腹黑", "傲娇", "高冷", "病娇", "社恐", "中二"]  # 设定标签词不应进入台词

RE_QUOTE = re.compile(r"[“\"]([^”\"]+)[”\"]")


def han(s):
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def pick_speaker(before, after):
    """先看引号前最近出现的人名，再看引号后紧跟的人名；都没有则返回 None。"""
    best, pos = None, -1
    for n in SPEAKERS:
        for m in re.finditer(re.escape(n), before):
            if m.start() >= pos:
                best, pos = n, m.start()
    if best and len(before) - pos <= 18:
        return best
    for n in SPEAKERS:
        if re.match(r"\s*" + re.escape(n), after):
            return n
    return None


def extract(path):
    items = []
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("[状态"):
            continue
        last_end, prev = 0, None
        for m in RE_QUOTE.finditer(s):
            text = m.group(1)
            if han(text) < 2 and not re.search(r"[！？]", text):
                last_end = m.end()
                continue
            who = pick_speaker(s[last_end:m.start()], s[m.end():m.end() + 14]) or prev or "（未标注）"
            items.append((i, who, text))
            prev, last_end = who, m.end()
    return items


def audit(items):
    warns = []
    for ln, who, text in items:
        n = han(text)
        lim = MAX_LEN.get(who)
        if lim and n > lim:
            warns.append((ln, who, f"单句 {n} 字，超出该人物建议上限 {lim}：是否一口气讲太多/不合声线/不合当前体能？", text))
        for w in BOOKISH:
            if w in text:
                warns.append((ln, who, f"书面连接词「{w}」：口语化改写，或确认此人是否会这样说", text))
        for w in LABEL_WORDS:
            if w in text:
                warns.append((ln, who, f"台词里出现设定标签词「{w}」：违反文本证据锁", text))
        if who == "红":
            for w in BAD_ADDRESS_FOR_HONG:
                if w in text:
                    warns.append((ln, who, f"红不得使用「{w}」，一律直呼全名", text))
        if re.search(r"(第一|第二|第三)[，,、：:]", text) or re.search(r"[①②③]", text):
            warns.append((ln, who, "台词里出现 PPT 式编号列举：拆成多轮短对话", text))
    return warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--speaker")
    args = ap.parse_args()

    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    path = Path(args.file)
    items = extract(path)
    by = {}
    for ln, who, text in items:
        by.setdefault(who, []).append((ln, text))

    print(f"=== {path.name}：共提取 {len(items)} 句台词 ===\n")
    for who, lines in sorted(by.items(), key=lambda kv: -len(kv[1])):
        if args.speaker and who != args.speaker:
            continue
        avg = sum(han(t) for _, t in lines) / len(lines)
        print(f"【{who}】{len(lines)} 句，平均 {avg:.0f} 字")
        for ln, t in lines:
            print(f"  L{ln:<4}{t}")
        print()

    warns = audit(items)
    if args.speaker:
        warns = [w for w in warns if w[1] == args.speaker]
    print("=== 体检 ===")
    if not warns:
        print("规则化体检无命中。仍须按《人物声线与成长档案》做遮名测试与成长格/状态锁人工核对。")
    for ln, who, msg, text in warns:
        print(f"  L{ln:<4}[{who}] {msg}\n        「{text[:60]}」")
    print("\n提示：本脚本只提取与初筛；七问（目的/渠道/状态/成长格/对象/遮名）必须人工逐条过。")
    sys.exit(1 if warns else 0)


if __name__ == "__main__":
    main()
