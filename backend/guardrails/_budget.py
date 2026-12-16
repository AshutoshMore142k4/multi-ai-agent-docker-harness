"""Hard limits for one run."""
import time


class BudgetExceeded(Exception):
    pass


class RunBudget:
    def __init__(self, max_tokens: int, max_seconds: float):
        self.max_tokens, self.max_seconds = max_tokens, max_seconds
        self.tokens = 0
        self._deadline = time.monotonic() + max_seconds

    def add_tokens(self, count: int) -> None:
        self.tokens += count

    def seconds_left(self) -> float:
        return self._deadline - time.monotonic()

    def check(self) -> None:
        """Call before spending more."""
        if self.tokens >= self.max_tokens:
            raise BudgetExceeded(f"Stopped: used {self.tokens} tokens (limit {self.max_tokens}).")
        if self.seconds_left() <= 0:
            raise BudgetExceeded(f"Stopped: ran longer than {int(self.max_seconds)} seconds.")
