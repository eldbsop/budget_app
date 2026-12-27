# 나만의 용돈 기입장

## 실행 방법
Python 3.9 이상, 외부 라이브러리 없음. `budget_app` 폴더의 바로 바깥에서 실행합니다.
(macOS/Linux는 `python3`)

    python -m budget_app --help

## 저장 파일 (기본 ./data, `--data-dir 폴더` 를 명령어 앞에 입력해 변경)
형식: JSONL(UTF-8, 한 줄에 JSON 하나)
- transactions.jsonl : id, type, date, amount, category, memo, tags
- categories.jsonl : name
- budgets.jsonl : month, amount

## 초기 실행
파일이 없으면 자동 생성합니다. 카테고리가 비어 있으면 food, transport, rent, salary, etc 를 만듭니다.

## 주요 명령
    추가 : python3 -m budget_app add
    목록 : python3 -m budget_app list --limit 5
    python3 -m budget_app search --from 2020-01-01 --to 2024-01-31 --type income
    python3 -m budget_app summary --month 2024-01 --top 3
    에산 설정: python3 -m budget_app budget set --month 2024-01 --amount 500000
    python3 -m budget_app budget show --month 2024-01
    python3 -m budget_app category add
    python3 -m budget_app category list
    python3 -m budget_app category remove --name food --replace-with etc
    python3 -m budget_app update --id TX-000001 --amount 9000
    python3 -m budget_app delete --id TX-000001
    python3 -m budget_app export --out export.csv --month 2024-01
    python3 -m budget_app import --from export.csv

## 수정(update) 방식
옵션 기반입니다. `--id` 는 필수이고, 바꿀 항목만 입력합니다.

## CSV 스키마 (UTF-8, 헤더 포함)
| column | required | 설명 |
|---|---|---|
| date | Y | YYYY-MM-DD |
| type | Y | income / expense |
| category | Y | 등록된 카테고리 |
| amount | Y | 양수 정수 |
| memo | N | 문자열 |
| tags | N | 쉼표 구분 문자열 |

오류가 있는 행은 건너뛰고 줄 번호와 이유를 출력합니다. 같은 파일을 두 번 가져오면 중복 등록됩니다.
