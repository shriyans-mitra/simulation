"""Ecosystem simulation core.

Pure numpy — NO pygame, NO drawing.  This module must stay import-clean so it
runs and tests headlessly:

    from simulation import World
    import config
    w = World(config.defaults())
    for _ in range(1000):
        w.tick()

Data-oriented design: agent state lives in parallel numpy arrays, one per
attribute, where index ``i`` always refers to agent ``i``.  There is no
per-agent object.  This vectorises cleanly and is the exact layout a future
numba/taichi/GPU port (or per-agent inherited traits) would bolt onto.

Cells are stackable: any number of agents may occupy one cell, and food may
share a cell with agents.
"""

import numpy as np


class World:
    # ------------------------------------------------------------------ #
    # Construction
    # ------------------------------------------------------------------ #
    def __init__(self, params, seed=None):
        """``params`` is the {key: value} dict produced by the setup panel
        (or config.defaults()).  ``seed`` is optional; pass an int for
        reproducible runs."""
        self.p = dict(params)
        self.rng = np.random.default_rng(seed)

        self.W = int(self.p["grid_w"])
        self.H = int(self.p["grid_h"])
        n = int(self.p["start_pop"])

        # --- agent state arrays (index i == agent i) ---
        self.x = self.rng.integers(0, self.W, size=n)          # grid column
        self.y = self.rng.integers(0, self.H, size=n)          # grid row
        self.health = np.full(n, float(self.p["start_health"]))
        self.sex = self.rng.integers(0, 2, size=n)             # 0 male, 1 female
        self.age = np.zeros(n, dtype=np.int64)                 # ticks lived
        self.cooldown = np.zeros(n, dtype=np.int64)            # ticks until repro
        # Per-agent lifespan: each agent dies of old age at its own max_age,
        # drawn at birth from [max_age_min, max_age_max].  Stored per-agent (not
        # a global) so lifespans vary, and so a future evolution step could let
        # it be inherited/mutated rather than re-rolled.
        self.max_age = self._roll_max_age(n)

        # --- food as a 2D boolean grid, indexed [row=y, col=x] ---
        # A boolean grid (rather than a set) is used because the movement step
        # already needs grid form for its vectorised nearest-food search.  Like
        # a set, it cannot stack food: a cell either has food or it does not.
        self.food = np.zeros((self.H, self.W), dtype=bool)

        # Food-spawning mode.  "random" (default) auto-scatters food each tick;
        # any other value (e.g. "mouse") disables auto-spawn — food is then
        # added externally via add_food().  The literals mirror config's
        # FOOD_MODE_*; simulation.py stays import-clean (numpy only) by not
        # importing config, so the default is spelled out here.
        self.auto_food = self.p.get("food_mode", "random") == "random"

        self.tick_count = 0

    # ------------------------------------------------------------------ #
    # The tick: executed once per simulation step, in this exact order.
    # Logging (step 7 of the spec) is performed by the caller (main.py /
    # logger.record) so this module stays dependency-free; see World.stats().
    # ------------------------------------------------------------------ #
    def tick(self):
        self._move()          # 1. step toward nearest food, else randomly
        self._pay_costs()     # 2. lose move_cost health, age++, cooldown--
        self._eat()           # 3. agents on food gain health; food consumed
        self._reproduce()     # 4. eligible male+female pairs spawn a newborn
        self._die()           # 5. drop agents with health<=0 or age>max_age
        self._spawn_food()    # 6. scatter food_rate new food cells
        self.tick_count += 1

    # ------------------------------------------------------------------ #
    # 1. Move
    # ------------------------------------------------------------------ #
    def _move(self):
        n = self.x.size
        if n == 0:
            return

        vision = int(self.p["vision"])
        if vision <= 0 or not self.food.any():
            # vision 0 (or no food anywhere) => everyone moves randomly
            self._random_step(np.ones(n, dtype=bool))
        else:
            # For every cell, find the nearest food cell within `vision`
            # (Manhattan).  Agents that can see food step one cell toward it
            # (diagonal allowed: +/-1 in x and/or y); the rest step randomly.
            nfx, nfy, dist = self._nearest_food_field(vision)
            ax, ay = self.x, self.y
            has_food = dist[ay, ax] <= vision     # `dist` holds true Manhattan dist
            dx = np.sign(nfx[ay, ax] - ax)
            dy = np.sign(nfy[ay, ax] - ay)
            self.x = np.where(has_food, ax + dx, ax)
            self.y = np.where(has_food, ay + dy, ay)
            self._random_step(~has_food)

        # Confine to the grid.
        np.clip(self.x, 0, self.W - 1, out=self.x)
        np.clip(self.y, 0, self.H - 1, out=self.y)

    def _random_step(self, mask):
        """Nudge the masked agents by a random {-1,0,1} in x and y.
        Caller is responsible for clamping to grid bounds afterwards."""
        k = int(mask.sum())
        if k == 0:
            return
        self.x[mask] += self.rng.integers(-1, 2, size=k)
        self.y[mask] += self.rng.integers(-1, 2, size=k)

    def _nearest_food_field(self, vision):
        """Bounded multi-source wavefront over the grid.

        Propagates, from every food cell outward up to `vision` Manhattan
        steps, (a) the distance to the nearest food and (b) the coordinates of
        that nearest food.  Returns (nfx, nfy, dist) grids indexed [y, x].
        Every cell within `vision` gets its exact Manhattan distance; cells
        beyond `vision` keep a value strictly greater than `vision` (often INF,
        but the diagonal relaxation order can leave a finite over-estimate),
        so callers must gate on ``dist <= vision`` rather than ``dist < INF``.

        Cost is O(vision * grid) and independent of agent count, so it scales
        to the full 10k-agent target without per-agent search loops.  Ties
        (two food cells equidistant) are broken by wavefront propagation order.
        """
        H, W = self.H, self.W
        INF = H + W + 1                                   # > any in-grid distance
        dist = np.full((H, W), INF, dtype=np.int32)
        nfx = np.full((H, W), -1, dtype=np.int64)
        nfy = np.full((H, W), -1, dtype=np.int64)

        fy, fx = np.nonzero(self.food)
        dist[fy, fx] = 0
        nfx[fy, fx] = fx
        nfy[fy, fx] = fy

        # Each (dst, src) pair relaxes one neighbour direction: `src` slices the
        # source cells, `dst` the cells they propagate into.  Shifting by one
        # cell with plain slicing replaces np.roll here -- the border row/column
        # that np.roll would wrap is simply left out of `dst`, so it keeps INF
        # (no upstream neighbour).  That is both cheaper than np.roll and folds
        # away the separate edge-blanking step the wraparound used to need.
        steps = (
            ((slice(1, None), slice(None)), (slice(0, -1), slice(None))),  # down
            ((slice(0, -1), slice(None)), (slice(1, None), slice(None))),  # up
            ((slice(None), slice(1, None)), (slice(None), slice(0, -1))),  # right
            ((slice(None), slice(0, -1)), (slice(None), slice(1, None))),  # left
        )
        # `vision` Bellman-Ford-style sweeps, each relaxing all four directions
        # once, guarantee correct distances out to `vision` cells.  The sweep
        # must stay the outer loop: a shortest Manhattan path may change
        # direction, so every direction has to be revisited each sweep.
        for _ in range(vision):
            for dst, src in steps:
                cand = dist[src] + 1                  # neighbour distance + 1 step
                better = cand < dist[dst]             # read old dist before writing
                dist[dst] = np.where(better, cand, dist[dst])
                nfx[dst] = np.where(better, nfx[src], nfx[dst])
                nfy[dst] = np.where(better, nfy[src], nfy[dst])
        return nfx, nfy, dist

    # ------------------------------------------------------------------ #
    # 2. Pay costs
    # ------------------------------------------------------------------ #
    def _pay_costs(self):
        if self.x.size == 0:
            return
        self.health -= self.p["move_cost"]
        self.age += 1
        # Decrement cooldown where above 0, leaving 0 at 0.
        self.cooldown = np.maximum(self.cooldown - 1, 0)

    # ------------------------------------------------------------------ #
    # 3. Eat
    # ------------------------------------------------------------------ #
    def _eat(self):
        n = self.x.size
        if n == 0:
            return
        ax, ay = self.x, self.y
        on_food = self.food[ay, ax]
        if not on_food.any():
            return

        # Tie-break rule for a shared food cell: the food is consumed exactly
        # once and the LOWEST-INDEX agent standing on it eats.  (np.nonzero
        # gives ascending indices; a stable sort by cell id keeps that order,
        # so the first occurrence per cell is the lowest-index agent.)
        idx = np.nonzero(on_food)[0]
        cellid = ay[idx] * self.W + ax[idx]
        order = np.argsort(cellid, kind="stable")
        cid_sorted = cellid[order]
        first = np.empty(cid_sorted.size, dtype=bool)
        first[0] = True
        first[1:] = cid_sorted[1:] != cid_sorted[:-1]
        winners = idx[order[first]]

        self.health[winners] += self.p["food_gain"]
        self.food[ay[winners], ax[winners]] = False

    # ------------------------------------------------------------------ #
    # 4. Reproduce
    # ------------------------------------------------------------------ #
    def _reproduce(self):
        n = self.x.size
        if n == 0:
            return

        thresh = self.p["repro_thresh"]
        cd = int(self.p["repro_cooldown"])
        cost = self.p["repro_cost"]

        # Eligible == over the health threshold AND off cooldown.
        eligible = (self.health > thresh) & (self.cooldown == 0)
        if not eligible.any():
            return

        males = np.nonzero(eligible & (self.sex == 0))[0]
        females = np.nonzero(eligible & (self.sex == 1))[0]
        if males.size == 0 or females.size == 0:
            return

        cells = self.y * self.W + self.x
        big = n + 1                                  # > any within-cell rank

        # Within each cell, rank eligible males 0,1,2,... and females 0,1,2,...
        # by ascending agent index.  The male of rank r pairs with the female
        # of rank r in the same cell, giving min(#males, #females) pairs.
        m_keys, m_idx = self._cell_rank_keys(males, cells, big)
        f_keys, f_idx = self._cell_rank_keys(females, cells, big)
        common, mi, fi = np.intersect1d(m_keys, f_keys, return_indices=True)
        if common.size == 0:
            return
        dads = m_idx[mi]
        moms = f_idx[fi]

        # Newborn per pair, on the parents' cell (read coords before growing
        # the arrays so the parent indices stay valid).
        bx = self.x[dads].copy()
        by = self.y[dads].copy()
        self._add_agents(bx, by, cd)

        # Both parents pay the cost and reset their cooldown.
        self.health[dads] -= cost
        self.health[moms] -= cost
        self.cooldown[dads] = cd
        self.cooldown[moms] = cd

    @staticmethod
    def _cell_rank_keys(members, cells, big):
        """For a subset of agent indices, return (keys, idx) where
        key = cell_id * big + within_cell_rank and idx[k] is the agent for
        keys[k].  Keys are unique within the subset, so equal keys across the
        male/female subsets identify a pair sharing a cell and rank."""
        cid = cells[members]
        order = np.argsort(cid, kind="stable")       # ascending agent idx per cell
        members_s = members[order]
        cid_s = cid[order]
        pos = np.arange(cid_s.size)
        is_start = np.empty(cid_s.size, dtype=bool)
        is_start[0] = True
        is_start[1:] = cid_s[1:] != cid_s[:-1]
        group_start = np.maximum.accumulate(np.where(is_start, pos, 0))
        rank = pos - group_start
        keys = cid_s * big + rank
        return keys, members_s

    def _roll_max_age(self, k):
        """Draw k per-agent lifespans uniformly from the current
        [max_age_min, max_age_max] range (read live, so newborns pick up range
        changes made on the control panel).  Endpoints are ordered defensively
        so min > max can't crash."""
        lo = int(self.p["max_age_min"])
        hi = int(self.p["max_age_max"])
        if lo > hi:
            lo, hi = hi, lo
        return self.rng.integers(lo, hi + 1, size=k)

    def _add_agents(self, bx, by, cooldown_val):
        """Append newborns to every state array (arrays grow at the end, so
        existing indices remain valid)."""
        p = bx.size
        if p == 0:
            return
        self.x = np.concatenate([self.x, bx.astype(self.x.dtype)])
        self.y = np.concatenate([self.y, by.astype(self.y.dtype)])
        self.health = np.concatenate(
            [self.health, np.full(p, float(self.p["start_health"]))])
        self.sex = np.concatenate(
            [self.sex, self.rng.integers(0, 2, size=p).astype(self.sex.dtype)])
        self.age = np.concatenate([self.age, np.zeros(p, dtype=self.age.dtype)])
        self.cooldown = np.concatenate(
            [self.cooldown, np.full(p, cooldown_val, dtype=self.cooldown.dtype)])
        self.max_age = np.concatenate(
            [self.max_age, self._roll_max_age(p).astype(self.max_age.dtype)])

    # ------------------------------------------------------------------ #
    # 5. Death
    # ------------------------------------------------------------------ #
    def _die(self):
        if self.x.size == 0:
            return
        keep = (self.health > 0) & (self.age <= self.max_age)
        if keep.all():
            return
        self.x = self.x[keep]
        self.y = self.y[keep]
        self.health = self.health[keep]
        self.sex = self.sex[keep]
        self.age = self.age[keep]
        self.cooldown = self.cooldown[keep]
        self.max_age = self.max_age[keep]

    # ------------------------------------------------------------------ #
    # 6. Spawn food
    # ------------------------------------------------------------------ #
    def _spawn_food(self):
        # In mouse mode there is no automatic spawning (food comes from
        # add_food); food_rate is inert.
        if not self.auto_food:
            return
        rate = int(self.p["food_rate"])
        if rate <= 0:
            return
        rx = self.rng.integers(0, self.W, size=rate)
        ry = self.rng.integers(0, self.H, size=rate)
        # Setting an already-food cell is a no-op (food does not stack), which
        # matches the set-of-cells representation the spec allows.
        self.food[ry, rx] = True

    def add_food(self, cx, cy):
        """Place food at integer cell (cx, cy) if it is in bounds.  Used by the
        mouse food-painting mode; a no-op for out-of-range cells."""
        if 0 <= cx < self.W and 0 <= cy < self.H:
            self.food[cy, cx] = True

    # ------------------------------------------------------------------ #
    # Stats (read-only snapshot for the logger / renderer)
    # ------------------------------------------------------------------ #
    def stats(self):
        n = int(self.x.size)
        if n == 0:
            avg_health = 0.0
            avg_age = 0.0
        else:
            avg_health = float(self.health.mean())
            avg_age = float(self.age.mean())
        return {
            "tick": self.tick_count,
            "population": n,
            "food_count": int(self.food.sum()),
            "avg_health": avg_health,
            "avg_age": avg_age,
        }
