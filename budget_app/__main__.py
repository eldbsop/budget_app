"""python -m budget_app 으로 실행하면 가장 먼저 여기가 동작한다."""
import sys

from .cli import main

sys.exit(main())
