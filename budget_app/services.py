"""프로그램의 규칙(추가, 검색, 요약, 가져오기 등)을 담당한다."""
import csv
import heapq
from collections import defaultdict
from pathlib import Path
from typing import Iterator, Optional

from .models import (AppError, Transaction, check_amount, check_date,
                     check_type, parse_tags)
from .storage import BudgetStore, CategoryStore, TransactionRepository

CSV_COLUMNS = ["date", "type", "category", "amount", "memo", "tags"]


def newest_key(t: Transaction) -> tuple[str, int]:
    return (t.date, int(t.id.split("-")[1]))


class BudgetService:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self.repo = TransactionRepository(data_dir)
        self.categories = CategoryStore(data_dir)
        self.budgets = BudgetStore(data_dir)

    def check_category(self, name: str) -> str:
        name = name.strip()
        names = self.categories.load()
        if name not in names:
            raise AppError(f"등록되지 않은 카테고리입니다: {name}",
                           f"사용 가능: {', '.join(names)} (추가: category add)")
        return name

    def add(self, type_: str, date_: str, amount: int, category: str,
            memo: str, tags: list[str]) -> Transaction:
        number = self.repo.next_number()
        t = Transaction(f"TX-{number:06d}", type_, date_, amount, category, memo, tags)
        self.repo.add_many([t])
        return t

    def search(self, date_from: Optional[str] = None, date_to: Optional[str] = None,
               category: Optional[str] = None, type_: Optional[str] = None,
               q: Optional[str] = None, tag: Optional[str] = None) -> Iterator[Transaction]:
        for t in self.repo.iter_all():
            if date_from and t.date < date_from:
                continue
            if date_to and t.date > date_to:
                continue
            if category and t.category != category:
                continue
            if type_ and t.type != type_:
                continue
            if q and q.lower() not in t.memo.lower():
                continue
            if tag and tag not in t.tags:
                continue
            yield t

    def latest(self, items: Iterator[Transaction], limit: Optional[int]) -> list[Transaction]:
        if limit is None:
            return sorted(items, key=newest_key, reverse=True)
        return heapq.nlargest(limit, items, key=newest_key)  # limit개만 기억한다

    def require(self, tx_id: str) -> None:
        if not any(t.id == tx_id for t in self.repo.iter_all()):
            raise AppError(f"없는 데이터입니다: {tx_id}", "list 명령으로 id를 확인하세요.")

    def delete(self, tx_id: str) -> None:
        self.require(tx_id)
        self.repo.rewrite(t for t in self.repo.iter_all() if t.id != tx_id)

    def update(self, tx_id: str, changes: dict) -> None:
        self.require(tx_id)

        def changed() -> Iterator[Transaction]:
            for t in self.repo.iter_all():
                if t.id == tx_id:
                    for name, value in changes.items():
                        setattr(t, name, value)
                yield t
        self.repo.rewrite(changed())

    def summary(self, month: str) -> tuple[int, int, int, list[tuple[str, int]]]:
        count = income = expense = 0
        by_category: dict[str, int] = defaultdict(int)
        for t in self.repo.iter_all():
            if not t.date.startswith(month):
                continue
            count += 1
            if t.type == "income":
                income += t.amount
            else:
                expense += t.amount
                by_category[t.category] += t.amount
        ranking = sorted(by_category.items(), key=lambda x: x[1], reverse=True)
        return count, income, expense, ranking

    def add_category(self, name: str) -> str:
        name = name.strip()
        names = self.categories.load()
        if not name:
            raise AppError("카테고리명이 비어 있습니다.", "예: hobby")
        if name in names:
            raise AppError(f"이미 있는 카테고리입니다: {name}", "category list 로 확인하세요.")
        self.categories.save(names + [name])
        return name

    def remove_category(self, name: str, replace_with: Optional[str]) -> None:
        self.check_category(name)
        used = any(t.category == name for t in self.repo.iter_all())
        if used:
            if not replace_with:
                raise AppError(f"'{name}' 카테고리를 사용하는 내역이 있습니다.",
                               "--replace-with 다른카테고리 를 함께 입력하세요.")
            self.check_category(replace_with)
            if replace_with == name:
                raise AppError("대체 카테고리가 삭제 대상과 같습니다.", "다른 이름을 입력하세요.")

            def moved() -> Iterator[Transaction]:
                for t in self.repo.iter_all():
                    if t.category == name:
                        t.category = replace_with
                    yield t
            self.repo.rewrite(moved())
        self.categories.save([n for n in self.categories.load() if n != name])

    def import_csv(self, source: Path) -> tuple[int, list[str]]:
        if not source.is_file():
            raise AppError(f"파일이 없습니다: {source}", "파일 경로를 확인하세요.")
        items: list[Transaction] = []
        errors: list[str] = []
        number = self.repo.next_number()
        with source.open(encoding="utf-8-sig", newline="") as f:  # 엑셀 BOM 허용
            reader = csv.DictReader(f)
            if not set(CSV_COLUMNS[:4]) <= set(reader.fieldnames or []):
                raise AppError("CSV 헤더가 올바르지 않습니다.", ",".join(CSV_COLUMNS))
            for line, row in enumerate(reader, 2):
                try:
                    items.append(Transaction(
                        id=f"TX-{number:06d}",
                        type=check_type(row["type"] or ""),
                        date=check_date(row["date"] or ""),
                        amount=check_amount(row["amount"] or ""),
                        category=self.check_category(row["category"] or ""),
                        memo=row.get("memo") or "",
                        tags=parse_tags(row.get("tags") or "")))
                    number += 1
                except AppError as e:
                    errors.append(f"{line}번째 줄: {e}")
        if items:
            self.repo.add_many(items)
        return len(items), errors

    def export_csv(self, out: Path, date_from: Optional[str], date_to: Optional[str]) -> int:
        if out.suffix.lower() != ".csv":  # 저장 파일을 실수로 덮어쓰지 않게 한다
            raise AppError("내보내기 파일은 .csv 여야 합니다.", "예: --out export.csv")
        count = 0
        with out.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            for t in self.search(date_from, date_to):
                row = {k: v for k, v in t.to_dict().items() if k in CSV_COLUMNS}
                row["tags"] = ",".join(t.tags)
                writer.writerow(row)
                count += 1
        return count
