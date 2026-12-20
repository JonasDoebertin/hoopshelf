import sys
from pathlib import Path

from tests.builders.scenarios import SCENARIOS


def main(arguments: list[str]) -> int:
    if len(arguments) != 2 or arguments[0] not in SCENARIOS:
        print(f"usage: python -m tests.builders <{'|'.join(SCENARIOS)}> <out.zip>", file=sys.stderr)
        return 2
    print(SCENARIOS[arguments[0]](Path(arguments[1])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
