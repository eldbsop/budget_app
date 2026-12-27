"""여러 함수에 공통으로 필요한 기능(예외 처리, 시간 측정)."""
import functools
import logging
import sys
import time
from typing import Callable

from .models import AppError


def handle_errors(func: Callable[..., int]) -> Callable[..., int]:
    """오류를 스택트레이스 대신 원인+힌트로 출력하고 종료 코드로 바꾼다."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs) -> int:
        try:
            return func(*args, **kwargs)
        except AppError as e:
            print(f"[오류] {e}", file=sys.stderr)
            if e.hint:
                print(f"[힌트] {e.hint}", file=sys.stderr)
            return 1
        except (KeyboardInterrupt, EOFError):
            print("\n[취소] 입력이 중단되었습니다.", file=sys.stderr)
            return 130
        except UnicodeError:
            print("[오류] 파일 인코딩을 읽을 수 없습니다.", file=sys.stderr)
            print("[힌트] CSV를 UTF-8 로 다시 저장하세요.", file=sys.stderr)
            return 1
        except OSError as e:
            print(f"[오류] 파일 작업 실패: {e}", file=sys.stderr)
            print("[힌트] 경로와 권한을 확인하세요.", file=sys.stderr)
            return 1
        except Exception as e:  # 예상 못 한 오류도 스택트레이스를 숨긴다
            print(f"[오류] 예상치 못한 문제: {e}", file=sys.stderr)
            print("[힌트] 입력값과 data 폴더의 파일을 확인하세요.", file=sys.stderr)
            return 1
    return wrapper


def log_time(func: Callable[..., int]) -> Callable[..., int]:
    """--verbose 옵션을 주면 실행 시간을 보여준다."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs) -> int:
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            logging.info("%s 실행 시간: %.4f초", func.__name__, time.perf_counter() - start)
    return wrapper
