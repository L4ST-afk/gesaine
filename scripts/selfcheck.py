#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""竹青Gesaine 公开件自检（零依赖、离线）。

六条判据，全部是「这仓已经踩过的坑」：
  R1 H1 只写卡名，不带副题           —— 「留门」曾挂在标题上
  R2 三语互链齐全                    —— 中／英／日各版 README 要能互相走到
  R3 本地相对链接不死                —— 明细卷下架后曾留一堆死链
  R4 references/ 白名单              —— 只放读者要看的件，作者账本不外发
  R5 无本机路径                      —— /Users/…、~/…、云盘品牌
  R6 无内部身份词与内部件名          —— 教师、太玉洞、教院塔、禅院塔、浮沙言…

退出码：0 全绿／1 有失败。用法：python3 scripts/selfcheck.py [仓根]
"""
from __future__ import annotations

import os
import re
import sys

H1_ALLOWED = {"竹青Gesaine", "Gesaine (竹青)"}
H1_FORBIDDEN_MARK = ("留门", "——", "：", "—")
REF_ALLOWED = {"naming.md"}
LANG_READMES = ("README.md", "README.en.md", "README.ja.md")

# R5 本机路径
PATH_PATTERNS = [
    (re.compile(r"/Users/[A-Za-z0-9_.-]+"), "/Users/<本机账户>"),
    (re.compile(r"~/\.(?:fluensand|daokao|aurora|perch)"), "本机配置目录"),
    (re.compile(r"坚果云|Nutstore"), "云盘品牌"),
]
# R6 内部身份词与内部件名
TERMS = [
    "教师", "教師", "太玉洞", "Tagnodon", "教院塔", "禅院塔", "Zojuta",
    "浮沙言", "Fluensand", "Perch", "perch", "派单", "三席", "船员",
]


def read(p: str) -> str:
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def md_files(root: str) -> list[str]:
    out = []
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", ".github", ".venv", "internal-reviews")]
        for n in files:
            # INTERNAL* 是作者账本，rsync 规则本就挡在镜像外；正本里跑时跳过，
            # 免得同一份判据在两侧给出不同结论。
            if n.endswith(".md") and not n.startswith("INTERNAL"):
                out.append(os.path.relpath(os.path.join(base, n), root))
    return sorted(out)


def h1_of(text: str) -> str:
    """跳过 YAML frontmatter，取第一个一级标题。"""
    body = text
    if text.startswith("---"):
        parts = text.split("\n---", 1)
        if len(parts) == 2:
            body = parts[1]
    m = re.search(r"^# (.+)$", body, re.M)
    return m.group(1).strip() if m else ""


def check(root: str) -> list[str]:
    fails: list[str] = []
    files = md_files(root)

    # R1
    for rel in files:
        name = os.path.basename(rel)
        if not (name.startswith("README") or name.startswith("SKILL")):
            continue
        h1 = h1_of(read(os.path.join(root, rel)))
        if not h1:
            fails.append(f"R1 {rel}: 没有一级标题")
        elif h1 not in H1_ALLOWED:
            fails.append(f"R1 {rel}: H1 应为卡名（{sorted(H1_ALLOWED)}），实为「{h1}」")
        elif any(mk in h1 for mk in H1_FORBIDDEN_MARK):
            fails.append(f"R1 {rel}: H1 带了副题或修饰「{h1}」")

    # R2
    for i, name in enumerate(LANG_READMES):
        p = os.path.join(root, name)
        if not os.path.exists(p):
            fails.append(f"R2 缺 {name}")
            continue
        text = read(p)
        for other in LANG_READMES:
            if other == name:
                continue
            if f"]({other})" not in text:
                fails.append(f"R2 {name} 未链到 {other}")

    # R3
    for rel in files:
        text = read(os.path.join(root, rel))
        for m in re.finditer(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text):
            target = m.group(1)
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            if not os.path.exists(os.path.join(root, os.path.dirname(rel), target)):
                fails.append(f"R3 {rel}: 死链 {target}")

    # R4
    refdir = os.path.join(root, "references")
    if os.path.isdir(refdir):
        for n in sorted(os.listdir(refdir)):
            if n.startswith(".") or n.startswith("INTERNAL"):
                continue
            if n not in REF_ALLOWED:
                fails.append(f"R4 references/{n}: 不在白名单（作者账本不随卡发布）")

    # R5 / R6
    for rel in files:
        for lineno, line in enumerate(read(os.path.join(root, rel)).splitlines(), 1):
            for pat, label in PATH_PATTERNS:
                if pat.search(line):
                    fails.append(f"R5 {rel}:{lineno}: 出现{label}")
            for term in TERMS:
                if term in line:
                    fails.append(f"R6 {rel}:{lineno}: 内部词「{term}」")
    return fails


def main() -> int:
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    fails = check(root)
    if fails:
        print(f"SELFCHECK_FAIL {len(fails)}")
        for f in fails:
            print("  ✗", f)
        return 1
    print(f"SELFCHECK_OK {len(md_files(root))} 篇")
    return 0


if __name__ == "__main__":
    sys.exit(main())
