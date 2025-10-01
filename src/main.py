import sys

from scanner import Scanner


def main():
    scanner = Scanner()
    exit_code = scanner.run(sys.argv[1:])
    sys.exit(exit_code)


if __name__ == '__main__':
    main()