# -*- coding: utf-8 -*-
"""
披露红线扫描器（确定性校验，辅助人工审稿，不能替代人工）

用法：
  python scripts/lint_disclosure.py chapters/第一卷/第012章-午夜戏院1.md
  python scripts/lint_disclosure.py --all          # 扫描全部 <90 章
  python scripts/lint_disclosure.py <file> --chapter 13   # 手动指定章号

原理：词表中每个禁语带“解锁章号”。章号 < 解锁章号 的文件出现该词即报警。
解锁章号 999 = 作者尚未指定，任何章节都不许出现。
词表与 bible/信息披露与知情边界表.md 的【C 禁语红线表】保持同步；解锁后在此处改数字。
"""
import re
import sys
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAPTER_DIR = ROOT / "chapters" / "第一卷"

# (编号, 正则, 解锁章号, 说明)
BANLIST = [
    ("L-01", r"鬼", 999, "“鬼”作为游戏生物/身份/牌型（日常熟语已白名单）"),
    ("L-02", r"人鬼|不能被杀死|无法被杀死|杀死.{0,4}伤害|伤害.{0,4}杀死|规则致死|只能通过规则", 999, "人鬼致死铁律属作者全知层"),
    ("L-03", r"免疫", 999, "鬼免疫 King 命令"),
    ("L-04", r"吞噬|吃掉.{0,3}灵魂|灵魂", 999, "灵魂吞噬/暗线任务"),
    ("L-05", r"化鬼|成鬼|变成鬼|复活|三胜|赢满|真鬼|人鬼综合|刷新生命", 999, "人死化鬼/三胜复活/永生代价"),
    ("L-06", r"死满|散队|重新匹配|重新分组|解除组队", 999, "死满3人散队机制"),
    ("L-07", r"主办方|管理员|永生|契约|诸葛|司徒", 999, "主办方/三大家族/永生契约"),
    ("L-08", r"亦鬼亦人|恩赐了郑敏|恩赐给郑敏|鬼的一面|鬼的本能", 999, "陈序身世暗线"),
    ("L-09", r"白组织|【白】|联盟高管|红分支|创立人", 17, "红的组织与身份（第017章邀请前不得明写）"),
    ("L-10", r"钟家千金|千金|调查处", 999, "钟晚身份对其他玩家暴露（现实线章节除外，见 --realworld）"),
    ("L-12", r"七宗罪|众生对等|面板对等", 999, "作者提纲式术语"),
]

# 日常熟语白名单：先从文本中抹掉这些再匹配，避免误报
IDIOM_WHITELIST = [
    "鬼迷心窍", "这鬼游戏", "鬼游戏", "鬼林子", "鬼地方", "鬼东西", "自私鬼", "鬼话", "见鬼",
    "鬼天气", "装神弄鬼", "鬼使神差", "鬼画符", "小鬼", "酒鬼", "赌鬼", "烟鬼", "懒鬼", "吝啬鬼",
    "胆小鬼", "穷鬼", "鬼才", "鬼点子", "捣鬼", "鬼头鬼脑", "鬼影", "闹鬼", "鬼混",
]

# 这些章节在现实线（苏城/松城），允许“调查处/千金”等现实身份词
REALWORLD_CHAPTERS = set(range(1, 11))


def chapter_number(path: Path):
    m = re.search(r"第0*(\d+)章", path.name)
    return int(m.group(1)) if m else None


def strip_idioms(line: str) -> str:
    for w in IDIOM_WHITELIST:
        line = line.replace(w, "□" * len(w))
    return line


def scan(path: Path, chapter: int):
    hits = []
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, raw in enumerate(text, 1):
        if not raw.strip():
            continue
        line = strip_idioms(raw)
        for code, pattern, unlock, note in BANLIST:
            if chapter >= unlock:
                continue
            if code == "L-10" and chapter in REALWORLD_CHAPTERS:
                continue
            for m in re.finditer(pattern, line):
                s = max(0, m.start() - 12)
                e = min(len(raw), m.end() + 12)
                hits.append((i, code, m.group(0), note, raw[s:e].replace("\n", " ")))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--all", action="store_true", help="扫描全部第 1~89 章")
    ap.add_argument("--chapter", type=int, help="手动指定章号（默认从文件名解析）")
    args = ap.parse_args()

    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    targets = [Path(f) for f in args.files]
    if args.all:
        targets += sorted(p for p in CHAPTER_DIR.glob("第*章-*.md") if (chapter_number(p) or 999) < 90)
    if not targets:
        ap.error("请指定章节文件或使用 --all")

    total = 0
    for p in targets:
        n = args.chapter or chapter_number(p)
        if n is None:
            print(f"[跳过] 无法从文件名解析章号：{p}")
            continue
        hits = scan(p, n)
        if not hits:
            print(f"[通过] 第{n:03d}章 {p.name}")
            continue
        print(f"[命中 {len(hits)} 处] 第{n:03d}章 {p.name}")
        for line_no, code, word, note, ctx in hits:
            print(f"  L{line_no:<4} {code} 「{word}」 {note}\n         …{ctx}…")
        total += len(hits)

    print("\n说明：命中≠一定违规，需逐条人工核对出处；但凡是角色/旁白/状态注直接讲出作者全知层设定的，一律按 P0 修改。")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()

