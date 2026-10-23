import time
from abc import ABC, abstractmethod
from typing import List

from .metrics import BenchmarkResult, calculate_results


class BenchmarkBase(ABC):
    def __init__(self, name: str):
        self.name = name
        self.latencies: List[float] = []
        self.errors = 0

    @abstractmethod
    def setup(self):
        pass

    @abstractmethod
    def run_iteration(self) -> float:
        pass

    @abstractmethod
    def cleanup(self):
        pass

    def run(self, iterations: int = 100) -> BenchmarkResult:
        self.setup()
        total_bytes = 0.0
        self.latencies = []
        self.errors = 0

        for _ in range(iterations):
            start = time.perf_counter()
            try:
                bytes_processed = self.run_iteration()
            except Exception:
                self.errors += 1
                bytes_processed = 0
            elapsed = time.perf_counter() - start
            self.latencies.append(elapsed * 1000.0)
            total_bytes += bytes_processed

        self.cleanup()
        return calculate_results(self.name, total_bytes, self.latencies, self.errors)
