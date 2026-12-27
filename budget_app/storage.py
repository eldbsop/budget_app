"""파일 읽기/쓰기만 담당한다. 형식은 JSONL(한 줄에 JSON 하나)."""
import json
import os
import tempfile
from pathlib import Path
from typing import Iterable, Iterator

from .models import AppError, Transaction


def read_jsonl(path: Path) -> Iterator[dict]:
    """한 줄씩 yield 한다. 파일 전체를 메모리에 올리지 않는다."""
    if not path.exists():
        return
    with path.open(encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                raise AppError(f"{path.name} {number}번째 줄이 손상되었습니다.",
                               "해당 줄을 고치거나 백업 파일로 복구하세요.")


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    """임시 파일에 다 쓴 뒤 한 번에 교체한다(원자적 교체)."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):  # 중간에 실패하면 원본은 그대로, 임시 파일만 삭제
            os.remove(tmp)


class TransactionRepository:
    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "transactions.jsonl"
        self.path.touch(exist_ok=True)

    def iter_all(self) -> Iterator[Transaction]:
        for row in read_jsonl(self.path):
            yield Transaction(**row)

    def next_number(self) -> int:
        return max((int(t.id.split("-")[1]) for t in self.iter_all()), default=0) + 1

    def add_many(self, items: list[Transaction]) -> None:
        def rows() -> Iterator[dict]:
            yield from read_jsonl(self.path)
            for t in items:
                yield t.to_dict()
        write_jsonl(self.path, rows())

    def rewrite(self, items: Iterable[Transaction]) -> None:
        write_jsonl(self.path, (t.to_dict() for t in items))


class CategoryStore:
    DEFAULTS = ["food", "transport", "rent", "salary", "etc"]

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "categories.jsonl"
        if not self.path.exists() or self.path.stat().st_size == 0:
            self.save(self.DEFAULTS)

    def load(self) -> list[str]:
        return [row["name"] for row in read_jsonl(self.path)]

    def save(self, names: list[str]) -> None:
        write_jsonl(self.path, ({"name": n} for n in names))


class BudgetStore:
    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "budgets.jsonl"
        self.path.touch(exist_ok=True)

    def load(self) -> dict[str, int]:
        return {row["month"]: row["amount"] for row in read_jsonl(self.path)}

    def set(self, month: str, amount: int) -> None:
        budgets = self.load()
        budgets[month] = amount
        write_jsonl(self.path, ({"month": m, "amount": a} for m, a in sorted(budgets.items())))
