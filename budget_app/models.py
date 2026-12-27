"""데이터 모양과 입력 검증."""
import re
from dataclasses import asdict, dataclass, field
from datetime import date

TYPES = ("income", "expense")


class AppError(Exception):
    """사용자에게 보여줄 오류. 원인(message)과 해결 힌트(hint)를 담는다."""

    def __init__(self, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.hint = hint


def check_date(text: str) -> str:
    text = text.strip()
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            raise ValueError
        date.fromisoformat(text)  # 13월, 40일 같은 값을 걸러낸다
    except ValueError:
        raise AppError("날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).", "예: 2024-01-15")
    return text


def check_month(text: str) -> str:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text.strip()):
        raise AppError("월 형식이 올바르지 않습니다 (YYYY-MM).", "예: 2024-01")
    return text.strip()


def check_type(text: str) -> str:
    text = text.strip().lower()
    if text not in TYPES:
        raise AppError("타입이 올바르지 않습니다.", "income 또는 expense 를 입력하세요.")
    return text


def check_amount(text: str) -> int:
    text = text.strip()
    if not re.fullmatch(r"[0-9]+", text) or int(text) <= 0:
        raise AppError("금액은 0보다 큰 정수여야 합니다.", "예: 15000 (쉼표 없이)")
    return int(text)


def parse_tags(text: str) -> list[str]:
    return [t.strip() for t in text.split(",") if t.strip()]


@dataclass
class Transaction:
    id: str
    type: str
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    def line(self) -> str:
        tags = " #" + " #".join(self.tags) if self.tags else ""
        return (f"{self.id} | {self.date} | {self.type:<7} | {self.category} | "
                f"{self.amount} | {self.memo}{tags}")
