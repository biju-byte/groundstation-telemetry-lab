import os

# Keep the background simulation idle during tests; tests call simulate_tick() directly.
os.environ.setdefault("TICK_SECONDS", "3600")
