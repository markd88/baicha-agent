from .commands import run_command
from .interactive import run_interactive


def main(argv: list[str] | None = None) -> int:
    args = [] if argv is None else argv
    if args:
        return run_command(args)
    return run_interactive()
