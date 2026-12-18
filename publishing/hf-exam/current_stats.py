# SPDX-License-Identifier: AGPL-3.0-only
"""Offline paired HF staging. No upload or repository credentials."""
import argparse
import hashlib
import json
from pathlib import Path
import stat

GENERATOR = "6a8c1cd4a7a31f3575d2efa151511c4fe54ae967"
MANIFEST = "48c593a62839692d49a0461d915470dd9465925b210131eac5dc00f2b7d8bd1b"
BASES = {
    "1st": ("491779036a96755e532bc79ce7b72263db93cf8d",
            "4483ba76865ed5fdcb5b4595b8f4f442aec992e9a61bd9910876526bfdce6790"),
    "2nd": ("6bc2f1b5353e09b7096c30261b9db53a95cbad41",
            "7ec35f0c8dadedae6964044012db3f285d8f8a80f009e44b1c1b691523c673c3"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    check(kind(info.st_mode) and not getattr(info, "st_file_attributes", 0) &
          stat.FILE_ATTRIBUTE_REPARSE_POINT, path)


def inventory(root, names):
    """Check exact case, even on Windows. Reject links and empty extra folders."""
    regular(root, True)
    for entry in root.iterdir():
        if entry.name in names:
            regular(entry)
            names.remove(entry.name)
        else:
            prefix = entry.name + "/"
            children = {n for n in names if n.startswith(prefix)}
            check(children, entry)
            inventory(entry, {n[len(prefix):] for n in children})
            names.difference_update(children)
    check(not names, sorted(names))


def pinned(root, name, sha):
    regular(root, True)
    regular(root / name)
    raw = (root / name).read_bytes()
    check(digest(raw) == sha, name)
    hashes = json.loads(raw)["sha256" if name == "manifest.json" else "file_sha256"]
    inventory(root, {name, *hashes})
    files = {name: raw}
    for key, expected in hashes.items():
        files[key] = (root / key).read_bytes()
        check(digest(files[key]) == expected, key)
    return files


def card(original, exam, source):
    url = f"https://huggingface.co/datasets/kapanet-dev/kapa-exam-{exam}/resolve/main/stats/current"
    labels = {"first.csv": "1차 5과목", "valuation.csv": "2차 실무·이론",
              "law.csv": "2차 보상법규", "categories.csv": "분류별 합계",
              "totals.csv": "회차별 합계", "manifest.json": "SHA-256 목록"}
    links = " · ".join(f"[{label}]({url}/{name})" for name, label in labels.items())
    intro = f"""## 최신 분류 통계 다운로드 (스키마 2)

{links}

두 시험 저장소의 `stats/current/`는 같은 집계입니다. 한 곳에서 한 번만 받으세요.
1차는 문항 수, 2차는 대문항과 소문항을 따로 봅니다. 제19~24회 2차는 대문항 집계만 있습니다.
제25~37회 2차 배점은 확인 3,865점과 미배분 35점입니다. 빈칸은 값 없음이며 0과 구별합니다.

[생성기와 열 설명](https://github.com/kapanet-dev/kapa_exam/tree/{GENERATOR}/publishing/topic-stats/current-export)
· 입력 커밋 `{source}`. 재현할 때는 같은 HF 커밋에서 여섯 파일을 받고 manifest와 대조하세요.

**기존 데이터셋(v3)** 아래 소개와 불러오기 예시, Parquet 주제 열, `taxonomy`,
`topic_stats`, `topic_stats_full`, 기존 보고서와 그림은 분류표 0.1.1 기준입니다.
최신 CSV와 합산하거나 누락값을 서로 보충하지 마세요.

Current aggregates are CSV downloads only. All dataset configurations and charts retain v3 labels.

"""
    text = original.decode()
    for heading in ("주제 분류와 회차별 통계", "주제별 출제 통계 / Topic statistics"):
        text = text.replace("## " + heading, "## 기존 v3 · " + heading)
    return text.replace("## 대상과 용도", intro + "## 대상과 용도", 1).encode()


def assemble(base, current):
    common = pinned(current, "manifest.json", MANIFEST)
    source = json.loads(common["manifest.json"])["source_commit"]
    regular(base, True)
    result = {}
    for exam, (revision, sha) in BASES.items():
        folder = "output-" + exam
        files = pinned(base / folder, "provenance.json", sha)
        original = files.pop("provenance.json")
        provenance = json.loads(original)
        files["v3/provenance.json"] = original
        files["v3/README.md"] = files["README.md"]
        files["README.md"] = card(files["README.md"], exam, source)
        files.update({"stats/current/" + k: v for k, v in common.items()})
        provenance["current_stats"] = dict(generator_commit=GENERATOR, source_commit=source,
                                           schema=2, manifest_sha256=MANIFEST, base_revision=revision)
        provenance["file_sha256"] = {k: digest(v) for k, v in files.items()}
        files["provenance.json"] = (json.dumps(provenance, ensure_ascii=False,
                                               indent=2, sort_keys=True) + "\n").encode()
        result.update({folder + "/" + k: v for k, v in files.items()})
    return result


def verify(root, files):
    inventory(root, set(files))
    for name, data in files.items():
        check((root / name).read_bytes() == data, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("current", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    files = assemble(args.base, args.current)
    if args.build:
        args.build.mkdir()
        for name, data in files.items():
            path = args.build / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
    verify(args.build or args.verify, files)


if __name__ == "__main__":
    main()
