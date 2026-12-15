"""Process-local circuit breaker for transient cloud provider failures."""

from enum import Enum, auto
from threading import Lock
from time import monotonic


class Admission(Enum):
    NORMAL = auto()
    PROBE = auto()


class CircuitBreaker:
    def __init__(self, failures=3, cooldown=30, clock=monotonic):
        self.threshold = failures
        self.cooldown = cooldown
        self.clock = clock
        self._lock = Lock()
        self._failures = 0
        self._open_until = None
        self._probe_in_flight = False

    def admit(self) -> Admission | None:
        with self._lock:
            if self._open_until is None:
                return Admission.NORMAL
            if self.clock() < self._open_until or self._probe_in_flight:
                return None
            self._probe_in_flight = True
            return Admission.PROBE

    def finish(self, admission: Admission, *, transient_failure: bool) -> None:
        with self._lock:
            if admission is Admission.PROBE:
                self._probe_in_flight = False
                self._open_until = self.clock() + self.cooldown if transient_failure else None
                self._failures = self.threshold if transient_failure else 0
            elif self._open_until is None:
                self._failures = self._failures + 1 if transient_failure else 0
                if self._failures >= self.threshold:
                    self._open_until = self.clock() + self.cooldown
