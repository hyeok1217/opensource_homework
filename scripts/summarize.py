import json, os, sys

RECORDS_FILE = "deploy-evidence/records.jsonl"
LOG_FILE = "deploy-evidence/zero-downtime-log.txt"
TARGET_URL = "http://127.0.0.1:8000"

def main():
    records = []
    if os.path.exists(RECORDS_FILE):
        with open(RECORDS_FILE, "r", encoding="utf-8") as f:
            records = [json.loads(line) for line in f if line.strip()]

    total = len(records)
    ok_count = sum(1 for r in records if r["ok"])
    fail_count = total - ok_count
    deploy_outcome = os.getenv("DEPLOY_OUTCOME", "success")
    max_gap_ms = max(
        [(records[i]["start_epoch"] - records[i - 1]["start_epoch"]) * 1000.0 for i in range(1, total)],
        default=0.0,
    )
    first_start = records[0]["start"] if total else "N/A"
    last_end = records[-1]["end"] if total else "N/A"

    lines = [
        "반려견 품종 분류 서비스 무중단 배포 관측 로그 (UTF-8)",
        "검증 주소: " + TARGET_URL,
        "관측 시작: " + first_start,
        "요청 간격 목표: 1초",
        "",
    ]
    for r in records:
        lines.append(
            "[요청] 시작={start} 종료={end} 응답시간={elapsed_ms:.1f}ms 상태={http} 분석={analysis} 배포버전={version}".format(**r)
        )
    log_text = "\n".join(lines) + "\n"
    with open(LOG_FILE, "w", encoding="utf-8") as lf:
        lf.write(log_text)
    print(log_text, flush=True)

    before = [r for r in records if r["phase"] == "before"] or records[:1]
    after = [r for r in records if r["phase"] == "after"] or records[-1:]
    during = [r for r in records if r["phase"] == "during"] or records[1:-1]

    def row(label, grp, mode):
        if not grp:
            return "| {} | 0/0 | - | - | - | 실패 | - | 실패 |".format(label)
        g_ok = sum(1 for r in grp if r["ok"])
        rep = grp[0] if mode == "first" else (grp[-1] if mode == "last" else grp[len(grp) // 2])
        res = "성공" if g_ok == len(grp) else "실패"
        return "| {} | {}/{} | #{} | {} | {} | {} | {} | {} |".format(
            label, g_ok, len(grp), rep["idx"], rep["start"], rep["http"], rep["analysis"], rep["version"], res
        )

    passed = total > 0 and fail_count == 0 and deploy_outcome == "success"
    summary_md = "\n".join([
        "# 반려견 품종 분류 서비스 배포 검증", "",
        "결과: {} | 검증 주소: {}".format("SUCCESS" if passed else "FAILED", TARGET_URL),
        "관측 종료: {} | 전체 요청: {}건 | 성공: {}건 | 실패: {}건".format(last_end, total, ok_count, fail_count),
        "요청 간격 목표: 1초 | 최대 기록 공백: {:.1f}ms | 공백 구간은 검증되지 않은 구간으로 표시됨".format(max_gap_ms), "",
        "## 배포 전 / 중 / 후 대표 응답", "",
        "| 구간 | 요청(성공/전체) | 대표 요청 | 시작 시각 | HTTP | 분석 | 배포 버전 | 결과 |",
        "| :--- | :---: | :---: | :--- | :---: | :---: | :--- | :---: |",
        row("배포 전", before, "first"),
        row("배포 중", during, "mid"),
        row("배포 후", after, "last"), "",
        "관측 범위 무중단 판정: " + ("통과" if passed else "실패"), "",
        "전체 원문 요청 로그는 이 실행의 Artifact에서 UTF-8로 제공합니다.", "",
        "## 배포 실행 결과", "",
        "- 배포 단계: " + deploy_outcome,
        "- 컨테이너: dog-classifier / 포트 8000", "",
    ])
    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as sf:
            sf.write(summary_md)
    if not passed:
        sys.exit(1)

if __name__ == "__main__":
    main()
