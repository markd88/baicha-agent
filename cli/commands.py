VERSION = "baicha 0.1.0"


def run_command(argv: list[str]) -> int:
    if argv == ["--help"]:
        print("Usage: python main.py [--help|--version|config]")
        return 0
    if argv == ["--version"]:
        print(VERSION)
        return 0
    if argv and argv[0] == "config":
        print("config command is not implemented yet")
        return 0

    print(f"Unknown command: {' '.join(argv)}")
    return 1
