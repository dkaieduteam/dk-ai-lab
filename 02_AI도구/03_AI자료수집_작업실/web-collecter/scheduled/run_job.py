"""scheduled/run_job.py — 무인 작업 하나를 돌리고 기록을 남긴다

Windows 작업 스케줄러가 부르는 입구다. PowerShell 실행 정책과 무관하게 python 하나로 돈다.

    .venv\\Scripts\\python.exe scheduled\\run_job.py quotes_toscrape_com

  - scheduled/<작업>/crawl_script.py 를 실행하고, 출력 전체를 scheduled/logs/<작업>_<시각>.log 에 남긴다
  - scheduled/logs/last_status.json 에 작업별 마지막 결과(성공/중단/오류)를 한 줄로 덮어쓴다
  - 성공하면 scripts/load_ledger.py 로 수집된자료/수집DB.db 에 쌓는다
  - 종료 코드: 0 성공 · 2 중단(UnattendedStop — 차단·로그인 실패 등, 사람이 볼 일) · 1 그 밖의 오류
"""
import json
import runpy
import sys
import traceback
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOGS = HERE / "logs"
sys.path.insert(0, str(HERE.parent / "scripts"))

from env_auth import MissingCredentials, NotAllowlisted, UnattendedStop  # noqa: E402

STOP_ERRORS = (UnattendedStop, NotAllowlisted, MissingCredentials)


class _Tee:
    def __init__(self, *streams):
        # pythonw.exe(창 없는 실행)에서는 sys.stdout/stderr 가 None 이다 — 기록 파일로만 쓴다
        self.streams = [s for s in streams if s is not None]

    def write(self, text):
        for s in self.streams:
            s.write(text)
        return len(text)

    def flush(self):
        for s in self.streams:
            s.flush()


def _record(job: str, status: str, message: str, log_path: Path) -> None:
    path = LOGS / "last_status.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data[job] = {"시각": datetime.now().isoformat(timespec="seconds"), "결과": status,
                 "내용": message, "기록": log_path.name}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("사용법: python scheduled/run_job.py <작업폴더이름>", file=sys.stderr)
        return 1
    job = argv[0]
    script = HERE / job / "crawl_script.py"
    if not script.exists():
        print(f"작업이 없습니다: {script}", file=sys.stderr)
        return 1

    LOGS.mkdir(exist_ok=True)
    log_path = LOGS / f"{job}_{datetime.now():%Y%m%d_%H%M%S}.log"
    with open(log_path, "w", encoding="utf-8") as log:
        tee_out, tee_err = _Tee(sys.stdout, log), _Tee(sys.stderr, log)
        with redirect_stdout(tee_out), redirect_stderr(tee_err):
            # setup_logger 의 StreamHandler 는 생성 시점의 sys.stderr 를 잡는다 — 리다이렉트 안에서 만들어지게 한다
            try:
                try:
                    runpy.run_path(str(script), run_name="__main__")
                    code = 0
                except SystemExit as exc:
                    code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
                    if code:
                        raise RuntimeError(f"종료 코드 {code}")
                status, message = "성공", "완료"
                try:  # 수집이 끝나면 수집 DB에 쌓는다. 수집 DB 적재가 실패해도 수집 결과는 성공으로 남긴다
                    import load_ledger
                    load_ledger.main([])
                except Exception as exc:  # noqa: BLE001
                    message = f"완료 (수집 DB 적재 실패: {type(exc).__name__}: {exc})"
                    print(f"[수집 DB] 적재 실패 — {exc}", file=sys.stderr)
            except STOP_ERRORS as exc:
                code, status, message = 2, "중단", str(exc)
                print(f"[중단] {exc}", file=sys.stderr)
            except Exception as exc:  # noqa: BLE001 — 무인 실행은 무엇이든 기록하고 끝낸다
                code, status, message = 1, "오류", f"{type(exc).__name__}: {exc}"
                traceback.print_exc()
    _record(job, status, message, log_path)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
