"""Logger utility dengan colored output"""


class Logger:
    COLORS = {
        'reset': '\033[0m',
        'bold': '\033[1m',
        'green': '\033[92m',
        'yellow': '\033[93m',
        'red': '\033[91m',
        'cyan': '\033[96m',
        'purple': '\033[95m',
        'white': '\033[97m',
    }

    def __init__(self, name: str = ""):
        self.name = name

    def _c(self, color: str, text: str) -> str:
        return f"{self.COLORS.get(color, '')}{text}{self.COLORS['reset']}"

    def banner(self, text: str):
        line = "─" * 55
        print(f"\n{self._c('cyan', line)}")
        print(f"{self._c('bold', f'  🎙️  {text}')}")
        print(f"{self._c('cyan', line)}")

    def step(self, num: int, text: str):
        print(f"\n{self._c('purple', f'[STEP {num}]')} {self._c('bold', text)}")

    def info(self, text: str):
        print(f"  {self._c('white', text)}")

    def success(self, text: str):
        print(f"  {self._c('green', '✅ ' + text)}")

    def warning(self, text: str):
        print(f"  {self._c('yellow', '⚠️  ' + text)}")

    def error(self, text: str):
        print(f"  {self._c('red', '❌ ' + text)}")
