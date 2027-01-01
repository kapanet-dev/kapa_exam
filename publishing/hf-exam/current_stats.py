# SPDX-License-Identifier: AGPL-3.0-only
"""Offline paired HF staging. No upload or repository credentials."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import stat

HF_SUBSET_GUIDE = """## HF에서 표 선택하기

subset(config)은 자료 종류입니다. 문항은 `original`, 분류 체계는 `taxonomy`, 수록 문항의 회차별 집계는 `topic_stats`에서 확인하세요.
각 표의 `train`은 해당 표 전체를 담은 단일 split입니다. 학습·평가용으로 나누지 않았습니다.
문항 정정이나 분류 변경을 반영해 새 판을 발행할 때 집계가 달라질 수 있습니다. 비교할 때는 같은 커밋의 문항과 통계를 사용하세요. 과거 빈도는 출제 예측값이 아닙니다."""

GENERATOR = "a333d898d0925c7bc23030f380022c252bdeef9b"
MANIFEST = "5c61d0c6701336b04d570b3dca5e6b6a0d8348c9098a49d78c7cc5056dbe739c"
BASES = {
    "1st": (
        "491779036a96755e532bc79ce7b72263db93cf8d",
        "4483ba76865ed5fdcb5b4595b8f4f442aec992e9a61bd9910876526bfdce6790",
    ),
    "2nd": (
        "6bc2f1b5353e09b7096c30261b9db53a95cbad41",
        "7ec35f0c8dadedae6964044012db3f285d8f8a80f009e44b1c1b691523c673c3",
    ),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    check(
        kind(info.st_mode)
        and not getattr(info, "st_file_attributes", 0)
        & stat.FILE_ATTRIBUTE_REPARSE_POINT,
        path,
    )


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
            inventory(entry, {n[len(prefix) :] for n in children})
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


SUBJECTS = {
    "1st": {
        "accounting": "회계학",
        "appraisal_law": "부동산관계법규",
        "civil_law": "민법",
        "economics": "경제학원론",
        "real_estate": "부동산학원론",
    },
    "2nd": {
        "appraisal_practice": "감정평가실무",
        "appraisal_theory": "감정평가이론",
        "compensation_law": "감정평가 및 보상법규",
    },
}


def area_tables(common, exam):
    def rows(name):
        return csv.DictReader(common[name].decode().splitlines()[1:])

    labels = {(r["subject"], r["major_id"]): r["major"] for r in rows("first.csv")}
    groups = {subject: {} for subject in SUBJECTS[exam]}
    for row in rows("categories.csv"):
        subject = row["subject"]
        if subject in groups:
            values = groups[subject].setdefault(row["category"], {})
            values[row["metric"]] = row["total"]

    metrics = {"questions": "문항 수"}
    if exam == "2nd":
        metrics = {
            "questions": "대문항 수",
            "subquestions": "소문항 수",
            "known_points": "확인 배점",
            "unallocated_points": "미배분 배점",
        }
    lines = ["## 현행법 기준 영역별 합계", ""]
    for subject, title in SUBJECTS[exam].items():
        check(groups[subject], subject)
        lines.extend(
            [
                f"### {title}",
                "",
                "| 영역 | " + " | ".join(metrics.values()) + " |",
                "|---|" + "---:|" * len(metrics),
            ]
        )
        for category, values in groups[subject].items():
            label = labels[subject, category] if exam == "1st" else category
            cells = [values.get(metric, "") for metric in metrics]
            if not any(int(cell or 0) for cell in cells):
                continue
            lines.append("| " + " | ".join([label, *cells]) + " |")
        lines.append("")
    return "\n".join(lines)


# Historical published statistics examples, never release parents.
EXAMPLE_REVISIONS = {
    "1st": "2299123060e95f77ac6f9c98b15b236b7abcb0f8",
    "2nd": "d5ee9b6d699c3a26ab7b6f4c90889ee929151882",
}


def table_guide(text, exam, counts):
    meanings = {
        "original": "객관식 원문 한 문항" if exam == "1st" else "서술형 원문 한 대문항",
        "revised": "원문에 대응하는 조판용 문안과 답",
        "evaluation_history": "한 문항의 판본별 평가 목록(평가 건수와 다름)",
        "taxonomy": "동결판 분류 항목",
        "topic_stats": "수록 원문 범위의 주제별 집계",
        "topic_stats_full": "제19–37회 주제별 집계(원문 미수록 회차 포함)",
    }
    check(text.count("## 대상과 용도") == 1, "missing or duplicate card anchor")
    check(set(counts) <= meanings.keys(), "unknown table")
    rows = "\n".join(
        f"| {key} | {counts[key]:,} | {label} |"
        for key, label in meanings.items()
        if key in counts
    )
    guide = f"""## 표별 수록 범위

| 구성 | train 행 수 | 한 행의 의미 |
|---|---:|---|
{rows}

각 표는 `data/<구성>/train.parquet` 한 파일입니다. 같은 문항을 여러 표에서 중복 집계하지 마세요.
통계에만 있는 회차는 원문 미수록이며 미출제를 뜻하지 않습니다.
문항 조회 시 아래 `<HF_COMMIT_SHA>`를 이 카드와 같은 HF 데이터셋의 40자리 커밋으로 바꾸세요.

"""
    return (
        text.replace("## 대상과 용도", guide + "## 대상과 용도")
        .replace(
            '"original", split="train"',
            '"original", revision="<HF_COMMIT_SHA>", split="train"',
        )
        .replace(
            f"kapa-exam-{exam}/data/original/",
            f"kapa-exam-{exam}@<HF_COMMIT_SHA>/data/original/",
        )
    )


def csv_guide(common, labels, exam):
    lines = ["| stats/current 파일 | 데이터 행 수 | 내용 |", "|---|---:|---|"]
    for name, label in labels.items():
        if name.endswith(".csv"):
            with io.StringIO(common[name].decode("utf-8-sig"), newline="") as stream:
                check(stream.readline().startswith("#"), name)
                count = sum(1 for _ in csv.DictReader(stream, strict=True))
            lines.append(f"| {name} | {count:,} | {label} |")
    revision = EXAMPLE_REVISIONS[exam]
    return (
        "\n".join(lines)
        + f"""

CSV는 첫 주석과 열 이름을 제외한 행 수이며 별도 split이 없습니다.
`totals.csv`는 과목·회차·지표별 합계입니다. 문항 수, 소문항 수와 배점(점)을 구분하며 누락은 0이 아닙니다.

### 고정판 조회 예시

과거 공개 HF 통계판에서 제37회 두 시험의 과목별 문항 수를 확인합니다.
아래 SHA는 예시 전용입니다. 이 카드의 문항과 대조할 때는 같은 데이터셋의 같은 판을 사용하세요.
[시험·출제 통계 컬렉션](https://huggingface.co/collections/kapanet-dev/kapanet-dev-exams-6b24f6bf3ea1198517ae199a)

```python
import csv
import io
from urllib.request import urlopen

base = "https://huggingface.co/datasets/kapanet-dev/kapa-exam-{exam}/resolve/{revision}/"
with urlopen(base + "stats/current/totals.csv", timeout=30) as response:
    stream = io.StringIO(response.read().decode("utf-8-sig"))
next(stream)  # 첫 줄은 라이선스 주석
rows = list(csv.DictReader(stream))
assert len(rows) == 267
for row in rows:
    if row["round"] == "37" and row["metric"] == "questions":
        print(row["subject"], row["total"])
```
"""
    )


def card(original, exam, source, common):
    url = f"https://huggingface.co/datasets/kapanet-dev/kapa-exam-{exam}/resolve/main/stats/current"
    labels = {
        "first.csv": "1차 5과목",
        "valuation.csv": "2차 실무·이론",
        "second_topics.csv": "2차 영역·주제별 회차 통계",
        "second_items.csv": "2차 문항별 분류와 세부 쟁점",
        "group_points.csv": "공동배점과 원문 근거",
        "admin_topics.csv": "행정법 세부주제 대응표(빈도 제외)",
        "law.csv": "2차 보상법규",
        "categories.csv": "분류별 합계",
        "totals.csv": "회차별 합계",
        "manifest.json": "SHA-256 목록",
    }
    links = " · ".join(f"[{label}]({url}/{name})" for name, label in labels.items())
    intro = f"""## 최신 분류 통계 다운로드 (스키마 4)

{links}

{csv_guide(common, labels, exam)}

두 시험 저장소의 `stats/current/`는 같은 집계입니다. 한 곳에서 한 번만 받으세요.
1차는 문항 수를 집계합니다. 민법의 민사특별법 영역은 집합건물법·부동산실명법·가등기담보법을 구분합니다. 관계법규의 도시정비법/소규모주택정비법은 한 영역에서 법률별 세부 주제를 보여 줍니다.

2차의 도시개발사업 환지와 정비사업 평가는 사업 유형에 따라 구분합니다. 2차는 세부 주제별 대문항 수를 제19회부터 제37회까지 집계합니다. 소문항 수와 확인 배점, 문항별 분류는 제25회부터 제37회까지 제공합니다. 제19회부터 제24회까지의 법규 소문항은 영역별 합계만 제공합니다.
제25회부터 제37회까지의 2차 배점은 확인 3,900점, 미배분 0점입니다. 개별 배점 3,890점과 공동배점 10점을 합한 값입니다. 공동배점은 자식에게 나누지 않고 공통 주제와 영역에 각각 한 번만 반영합니다. 빈칸은 값 없음이며 0과 구별합니다.

[생성기와 열 설명](https://github.com/kapanet-dev/kapa_exam/tree/{GENERATOR}/publishing/topic-stats/current-export)
· 입력 커밋 `{source}`. 재현할 때는 같은 HF 커밋에서 열 파일을 받고 manifest와 대조하세요.

`first.csv`와 `second_topics.csv` 끝의 여섯 열은 공식 자료의 목차를 참고한 편집 분류입니다.
`authority`는 법령·기준명, `part`·`chapter`·`section`은 목차 위치, `source_url`은 참고 링크, `basis`는 대응 근거나 보류 사유입니다.
법령 링크는 조회 시점의 본문을 가리키며 시험 당시 적용 조문이나 공식 출제 분류를 뜻하지 않습니다.
실무기준은 국토교통부고시 제2023-522호를 참고했고 K-IFRS의 chapter는 기준서 번호입니다.
대응이 불명확하면 해당 위치를 비워 둡니다. 기존 major와 minor를 그대로 사용하세요.

현행 통계는 `categories.csv`의 전체 기간 합계이며 1차 영역명은 `first.csv` 기준입니다.
1차 부동산학원론은 제27회부터 제37회까지, 나머지 1차 과목은 제19회부터 제37회까지 집계합니다. 2차 소문항과 배점은 제25회부터 제37회까지만 집계합니다.
현행법 분류는 학습용 편집 기준입니다. 원문은 출제 당시 기준을 유지합니다.
Parquet 주제 열과 통계 설정은 동결된 분류이므로 현행 CSV와 합산하지 마세요.
동결판 설명은 [보관 카드](v3/README.md)에서 확인하세요.

Current tables use the CSV classification. Parquet topic labels remain frozen.

{area_tables(common, exam)}
"""
    text = original.decode()
    start = text.index("## 주제 분류와 회차별 통계")
    resume = text.index("## 불러오기", start)
    end = text.index("## 주제별 출제 통계 / Topic statistics", resume)
    text = (text[:start] + HF_SUBSET_GUIDE + "\n\n" + text[resume:end]).rstrip() + "\n"
    text = text.replace(
        "reviewed topic labels (taxonomy 0.1.1) and per-round topic statistics",
        "frozen Parquet topic labels and separate current CSV statistics",
    )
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
        base_card = table_guide(files["README.md"].decode(), exam, provenance["counts"])
        files["README.md"] = card(base_card.encode(), exam, source, common)
        files.update({"stats/current/" + k: v for k, v in common.items()})
        provenance["current_stats"] = dict(
            generator_commit=GENERATOR,
            source_commit=source,
            toc=dict(
                input="publishing/topic-stats/current-export/toc.csv",
                key=["subject", "major", "minor"],
                tables=["first.csv", "second_topics.csv"],
            ),
            schema=4,
            manifest_sha256=MANIFEST,
            base_revision=revision,
        )
        provenance["file_sha256"] = {k: digest(v) for k, v in files.items()}
        files["provenance.json"] = (
            json.dumps(provenance, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode()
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
