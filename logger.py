"""Per-tick stats collection and matplotlib summary plots.

Independent of pygame and of simulation internals: it consumes World.stats()
dicts, so simulation.py stays import-clean.  matplotlib is imported lazily
(only when plotting) so headless tick loops never need it.
"""


class Logger:
    def __init__(self):
        self.ticks = []
        self.population = []
        self.food_count = []
        self.avg_health = []
        self.avg_age = []

    def record(self, world):
        """Append this tick's stats and return the snapshot (so callers can
        reuse it, e.g. to hand straight to the renderer)."""
        s = world.stats()
        self.ticks.append(s["tick"])
        self.population.append(s["population"])
        self.food_count.append(s["food_count"])
        self.avg_health.append(s["avg_health"])
        self.avg_age.append(s["avg_age"])
        return s

    def show_plots(self):
        """Show summary graphs over time.  Population vs time is the primary
        output — it reveals equilibrium vs. oscillation vs. collapse."""
        if not self.ticks:
            print("No data recorded; nothing to plot.")
            return

        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(2, 2, figsize=(11, 7))
        fig.suptitle("Ecosystem simulation — summary")

        panels = [
            (axes[0][0], self.population, "Population over time (primary)",
             "population", "tab:blue"),
            (axes[0][1], self.food_count, "Food over time",
             "food cells", "tab:green"),
            (axes[1][0], self.avg_health, "Average health over time",
             "avg health", "tab:red"),
            (axes[1][1], self.avg_age, "Average age over time",
             "avg age", "tab:purple"),
        ]
        for ax, series, title, ylabel, color in panels:
            ax.plot(self.ticks, series, color=color)
            ax.set_title(title)
            ax.set_xlabel("tick")
            ax.set_ylabel(ylabel)
            ax.grid(True, alpha=0.3)

        fig.tight_layout()
        plt.show()
