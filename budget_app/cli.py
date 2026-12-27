"""터미널 명령을 해석하고 입력/출력을 담당한다."""
import argparse
import logging
import sys
from pathlib import Path
from typing import Callable, Optional, TypeVar

from .decorators import handle_errors, log_time
from .models import (AppError, check_amount, check_date, check_month,
                     check_type, parse_tags)
from .services import BudgetService

T = TypeVar("T")


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # 옵션 오류도 같은 형식으로
        print(f"[오류] 명령 입력이 올바르지 않습니다: {message}", file=sys.stderr)
        print(f"[힌트] {self.prog} --help", file=sys.stderr)
        sys.exit(2)


def positive(text: str) -> int:
    if not text.isdigit() or int(text) <= 0:
        raise argparse.ArgumentTypeError("1 이상의 정수를 입력하세요")
    return int(text)


def build_parser() -> Parser:
    p = Parser(prog="python -m budget_app", description="나만의 용돈 기입장")
    p.add_argument("--data-dir", default="./data", help="저장 폴더 (명령어 앞에 입력)")
    p.add_argument("--verbose", action="store_true", help="실행 시간 출력")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("add", help="거래 추가(대화형)")

    c = sub.add_parser("list", help="거래 목록")
    c.add_argument("--limit", type=positive, default=10)

    c = sub.add_parser("search", help="거래 검색")
    c.add_argument("--from", dest="date_from")
    c.add_argument("--to", dest="date_to")
    c.add_argument("--category")
    c.add_argument("--type")
    c.add_argument("--q", help="메모 키워드")
    c.add_argument("--tag")

    c = sub.add_parser("summary", help="월별 요약")
    c.add_argument("--month", required=True)
    c.add_argument("--top", type=positive, default=3)

    c = sub.add_parser("budget", help="예산 설정/조회")
    b = c.add_subparsers(dest="action", required=True)
    s = b.add_parser("set", help="예산 저장")
    s.add_argument("--month", required=True)
    s.add_argument("--amount", required=True)
    s = b.add_parser("show", help="예산 조회")
    s.add_argument("--month", required=True)

    c = sub.add_parser("category", help="카테고리 관리")
    a = c.add_subparsers(dest="action", required=True)
    a.add_parser("add", help="추가(대화형)")
    a.add_parser("list", help="목록")
    s = a.add_parser("remove", help="삭제")
    s.add_argument("--name", required=True)
    s.add_argument("--replace-with")

    c = sub.add_parser("update", help="거래 수정(옵션 방식)")
    c.add_argument("--id", required=True)
    for name in ("date", "type", "category", "amount", "memo", "tags"):
        c.add_argument(f"--{name}")

    c = sub.add_parser("delete", help="거래 삭제")
    c.add_argument("--id", required=True)

    c = sub.add_parser("import", help="CSV 가져오기")
    c.add_argument("--from", dest="source", required=True)

    c = sub.add_parser("export", help="CSV 내보내기")
    c.add_argument("--out", required=True)
    c.add_argument("--month")
    c.add_argument("--from", dest="date_from")
    c.add_argument("--to", dest="date_to")
    return p


def ask(prompt: str, check: Callable[[str], T]) -> T:
    """올바른 값이 들어올 때까지 다시 묻는다."""
    while True:
        try:
            return check(input(prompt))
        except AppError as e:
            print(f"[오류] {e}\n[힌트] {e.hint}")


def optional(value: Optional[str], check: Callable[[str], str]) -> Optional[str]:
    return None if value is None else check(value)


def show(items: list) -> None:
    for t in items:
        print(t.line())
    if not items:
        print("데이터 없음")


def cmd_add(s: BudgetService, a: argparse.Namespace) -> None:
    date_ = ask("날짜(YYYY-MM-DD): ", check_date)
    type_ = ask("타입(income/expense): ", check_type)
    category = ask("카테고리: ", s.check_category)
    amount = ask("금액(양수): ", check_amount)
    memo = input("메모(선택): ").strip()
    tags = parse_tags(input("태그(쉼표로 구분, 없으면 엔터): "))
    t = s.add(type_, date_, amount, category, memo, tags)
    print(f"[저장 완료] id={t.id}")


def cmd_list(s: BudgetService, a: argparse.Namespace) -> None:
    show(s.latest(s.repo.iter_all(), a.limit))


def cmd_search(s: BudgetService, a: argparse.Namespace) -> None:
    found = s.search(optional(a.date_from, check_date), optional(a.date_to, check_date),
                     a.category, optional(a.type, check_type), a.q, a.tag)
    show(s.latest(found, None))


def cmd_summary(s: BudgetService, a: argparse.Namespace) -> None:
    month = check_month(a.month)
    count, income, expense, ranking = s.summary(month)
    budget = s.budgets.load().get(month)
    if count == 0:
        print("데이터 없음")
    else:
        print(f"총 수입: {income}원\n총 지출: {expense}원\n잔액: {income - expense}원")
    if budget:
        print(f"예산: {budget}원 (사용률 {expense / budget * 100:.1f}%)")
        if expense > budget:
            print(f"[경고] 예산을 {expense - budget}원 초과했습니다!")
    if ranking:
        print(f"\n지출 TOP {a.top}")
        for i, (name, total) in enumerate(ranking[:a.top], 1):
            print(f"{i}) {name} {total}원")


def cmd_budget(s: BudgetService, a: argparse.Namespace) -> None:
    month = check_month(a.month)
    if a.action == "set":
        amount = check_amount(a.amount)
        s.budgets.set(month, amount)
        print(f"[저장 완료] {month} 예산 {amount}원")
    else:
        amount = s.budgets.load().get(month)
        print(f"{month} 예산 {amount}원" if amount else "데이터 없음")


def cmd_category(s: BudgetService, a: argparse.Namespace) -> None:
    if a.action == "add":
        print(f"[저장 완료] category={s.add_category(input('카테고리명: '))}")
    elif a.action == "list":
        for name in s.categories.load():
            print(f"- {name}")
    else:
        s.remove_category(a.name, a.replace_with)
        print(f"[삭제 완료] category={a.name}")


def cmd_update(s: BudgetService, a: argparse.Namespace) -> None:
    checks = {"date": check_date, "type": check_type, "category": s.check_category,
              "amount": check_amount, "memo": str.strip, "tags": parse_tags}
    changes = {name: check(getattr(a, name)) for name, check in checks.items()
               if getattr(a, name) is not None}
    if not changes:
        raise AppError("수정할 항목이 없습니다.", "예: update --id TX-000001 --amount 9000")
    s.update(a.id, changes)
    print(f"[수정 완료] id={a.id}")


def cmd_delete(s: BudgetService, a: argparse.Namespace) -> None:
    s.delete(a.id)
    print(f"[삭제 완료] id={a.id}")


def cmd_import(s: BudgetService, a: argparse.Namespace) -> None:
    imported, errors = s.import_csv(Path(a.source))
    for message in errors:
        print(f"[건너뜀] {message}")
    print(f"[완료] imported={imported}, skipped={len(errors)}")


def cmd_export(s: BudgetService, a: argparse.Namespace) -> None:
    if not (a.month or a.date_from or a.date_to):
        raise AppError("내보낼 조건이 없습니다.", "--month 또는 --from/--to 를 입력하세요.")
    start = optional(a.date_from, check_date)
    end = optional(a.date_to, check_date)
    if a.month:  # 문자열 비교이므로 -31 은 그 달의 마지막까지 포함한다
        month = check_month(a.month)
        start = max(start or "", f"{month}-01")
        end = min(end or "9999", f"{month}-31")
    count = s.export_csv(Path(a.out), start, end)
    print(f"[완료] {a.out} ({count} records)")


@handle_errors
@log_time
def run(args: argparse.Namespace) -> int:
    service = BudgetService(Path(args.data_dir))
    commands = {"add": cmd_add, "list": cmd_list, "search": cmd_search,
                "summary": cmd_summary, "budget": cmd_budget, "category": cmd_category,
                "update": cmd_update, "delete": cmd_delete,
                "import": cmd_import, "export": cmd_export}
    commands[args.command](service, args)
    return 0


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="[로그] %(message)s")
    return run(args)
