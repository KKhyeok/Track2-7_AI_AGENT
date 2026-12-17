"""기능 · 테스트 ID 검사의 공통 로직 (test_2_ids.py · test_3_ids.py가 쓴다).

CLAUDE.md 「기능 · 테스트 ID」 규칙이 지켜지는지, 매핑(notes/FEATURE_MAP.md)과 테스트 주석이 어긋나지 않는지 본다.

- 형식: 기능 ID `F-{DOMAIN}-{NNN}`, 테스트 ID `T-{DOMAIN}-{NNN}-{TYPE}-{NNN}`
- 매핑의 한 행: `| 기능 ID | 기능 | 코드(파일:함수 · …) | 테스트(T-ID → 테스트 이름 / …) | 검증 기준 |`
- 테스트 주석: 테스트 함수 바로 위 `# 기능: … · F-… · T-…`
- 테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다. 코드 칸의 「(새)」는 아직 없는 파일이라 존재를 보지 않는다.
"""

import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAP_FILE = APP / "notes" / "FEATURE_MAP.md"
TEST_DIRS = [APP / "catalog" / "tests", APP / "reservations" / "tests"]

DOMAINS = {"CATALOG", "PRICING", "PICKUP", "COMMON"}
TYPES = {"FUNC", "REG", "INT", "PERF"}
FEATURE_ID = re.compile(r"^F-([A-Z]+)-(\d{3})$")
TEST_ID = re.compile(r"^T-([A-Z]+)-(\d{3})-([A-Z]+)-(\d{3})$")
TEST_REF = re.compile(r"(T-[A-Z]+-\d{3}-[A-Z]+-\d{3})\s*→\s*(test_\w+)")
COMMENT = re.compile(r"#.*?(F-[A-Z]+-\d{3})\s*·\s*(T-[A-Z]+-\d{3}-[A-Z]+-\d{3})")


def mapping_rows(domains):
    """매핑 표의 기능 행 → [{"id", "name", "code", "tests"(문자열), "refs"[(T-ID, 테스트 이름)]}]"""
    rows = []
    for line in MAP_FILE.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not cells[0].startswith("F-"):
            continue
        feature = FEATURE_ID.match(cells[0])
        if feature and feature.group(1) not in domains:
            continue
        rows.append({"id": cells[0], "name": cells[1], "code": cells[2], "tests": cells[3], "refs": TEST_REF.findall(cells[3])})
    return rows


def test_comments(domains):
    """테스트 파일의 `# 기능: … · F-… · T-…` 주석 → [(F-ID, T-ID, 테스트 이름, 파일)]"""
    found = []
    for folder in TEST_DIRS:
        for file in sorted(folder.glob("test_*.py")):
            lines = file.read_text(encoding="utf-8").splitlines()
            for number, line in enumerate(lines):
                match = COMMENT.search(line)
                if not match or match.group(1).split("-")[1] not in domains:
                    continue
                name = next((m.group(1) for l in lines[number + 1:number + 4] if (m := re.match(r"\s*def (test_\w+)", l))), None)
                found.append((match.group(1), match.group(2), name, file.name))
    return found


def format_and_duplicates(domains):
    """ID 형식 · 중복 오류 목록."""
    errors, seen_features, seen_tests = [], set(), set()
    for row in mapping_rows(domains):
        feature = FEATURE_ID.match(row["id"])
        if not feature or feature.group(1) not in DOMAINS:
            errors.append(f"기능 ID 형식 오류: {row['id']}")
        if row["id"] in seen_features:
            errors.append(f"기능 ID 중복: {row['id']}")
        seen_features.add(row["id"])
        for test_id, _ in row["refs"]:
            test = TEST_ID.match(test_id)
            if not test or test.group(1) not in DOMAINS or test.group(3) not in TYPES:
                errors.append(f"테스트 ID 형식 오류: {test_id}")
            elif f"{test.group(1)}-{test.group(2)}" != row["id"][2:]:
                errors.append(f"테스트 ID {test_id}가 기능 {row['id']}의 것이 아니다")
            if test_id in seen_tests:
                errors.append(f"테스트 ID 중복(매핑): {test_id}")
            seen_tests.add(test_id)
    comment_ids = [t for _, t, _, _ in test_comments(domains)]
    for test_id in set(comment_ids):
        if comment_ids.count(test_id) > 1:
            errors.append(f"테스트 ID 중복(주석): {test_id}")
    return errors


def mapping_vs_comments(domains):
    """매핑과 테스트 주석이 어긋나는 곳(누락) 오류 목록."""
    errors = []
    in_map = {(t, n): row["id"] for row in mapping_rows(domains) for t, n in row["refs"]}
    in_tests = {(t, n): f for f, t, n, _ in test_comments(domains)}
    for (test_id, name), feature in in_map.items():
        if (test_id, name) not in in_tests:
            errors.append(f"매핑 {feature}의 {test_id} → {name}에 맞는 테스트 주석이 없다")
        elif in_tests[(test_id, name)] != feature:
            errors.append(f"{test_id}의 주석 기능 ID({in_tests[(test_id, name)]})가 매핑({feature})과 다르다")
    for (test_id, name), feature in in_tests.items():
        if (test_id, name) not in in_map:
            errors.append(f"테스트 {name}의 주석 {test_id}가 매핑에 없다")
    return errors


def broken_references(domains):
    """끊어진 참조 오류 목록: 매핑이 가리키는 테스트 이름 · 코드 파일이 실제로 있는가."""
    errors = []
    test_text = "\n".join(f.read_text(encoding="utf-8") for d in TEST_DIRS for f in d.glob("test_*.py"))
    for row in mapping_rows(domains):
        for _, name in row["refs"]:
            if not re.search(rf"def {name}\(", test_text):
                errors.append(f"{row['id']}의 테스트 {name}가 없다")
        for item in re.split(r"\s·\s", row["code"]):
            item = item.strip()
            if not item or item == "공용" or "(새)" in item:
                continue
            path = item.split(":", 1)[0].replace("(공용)", "").strip()
            if path.endswith("/") or " " in path:
                continue
            if not (APP / path).exists():
                errors.append(f"{row['id']}의 코드 {path}가 없다")
    return errors
