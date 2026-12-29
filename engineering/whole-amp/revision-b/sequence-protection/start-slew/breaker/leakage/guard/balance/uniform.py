"""Replay the full warm grid with matching reciprocal ports and solver settings."""
from mirror import run
import hot_grid

if __name__ == "__main__":
    results = hot_grid.run(run, "uniform", range(44), 3, (1,), 18)
    assert all("sha" in x for x in results)
