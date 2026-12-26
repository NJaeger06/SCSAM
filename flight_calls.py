"""One-shot flight changes. Track telemetry even while a toggle is muted."""
FLIGHT_TOGGLES = {
    "COUPLING": "Coupled mode", "LIMITER": "Speed limiter",
    "BOOST_50": "Boost 50%", "BOOST_LOW": "Boost low (25%)",
    "BOOST_CRIT": "Boost critical (10%)",
    "BOOST_OFF": "Boost unavailable", "BOOST_ON": "Boost available",
}
FLIGHT_VOICES = {
    "COUPLED": "Coupled", "DECOUPLED": "Decoupled",
    "LIMITER_ON": "SpeedLimiterOn", "LIMITER_OFF": "SpeedLimiterOff",
    "BOOST_50": "Boost50", "BOOST_LOW": "BoostLow", "BOOST_CRIT": "BoostCritical",
    "BOOST_OFF": "BoostUnavailable", "BOOST_ON": "BoostAvailable",
}
MODES = {
    "COUPLING": ("ifcs_coupled", "COUPLED", "DECOUPLED"),
    "LIMITER": ("ifcs_speed_limiter", "LIMITER_ON", "LIMITER_OFF"),
}
# The first eligible crossing wins if several thresholds pass in one frame.
LIMITS = {"BOOST_CRIT": .10, "BOOST_LOW": .25, "BOOST_50": .50}
MARGIN = .05
EPS = 1e-7


class FlightCalls:
    def __init__(self):
        self.modes = {}
        self.locked = None
        self.level = None
        self.armed = set()
        self.pending_boost = None

    def prune(self, warnings, now):
        if self.pending_boost:
            key, expiry = self.pending_boost
            if not warnings[key] or now >= expiry:
                self.pending_boost = None

    def mode_changes(self, flight, read, warnings):
        """Emit mode transitions on this frame only, independent of the warning queue."""
        settings = read(flight, "settings")
        for key, (field, on, off) in MODES.items():
            state = read(settings, field)
            active = read(state, "active") if read(state, "enabled") else None
            old, self.modes[key] = self.modes.get(key), active
            if active is not None and old is not None and old != active and warnings[key]:
                yield key, on if active else off

    def update_boost(self, flight, read, warnings, now):
        self.prune(warnings, now)
        boost = read(read(flight, "instruments"), "boost")
        level = read(boost, "reserves")
        locked = read(boost, "critical")
        # A blank proto3 message also decodes as zero reserves, false lockout.
        if level is None or not 0 <= level <= 1 or (level == 0 and not locked):
            self.level = self.locked = None
            self.armed.clear()
            self.pending_boost = None
            return
        last, self.level = self.level, level
        was_locked, self.locked = self.locked, locked
        if last is None:
            self.armed = {k for k, v in LIMITS.items() if level > v + EPS}
            return

        for key, limit in LIMITS.items():
            if level >= limit + MARGIN - EPS:
                self.armed.add(key)
        crossed = [k for k, v in LIMITS.items() if last > v + EPS >= level]
        eligible = [k for k in crossed if k in self.armed and warnings[k]]
        self.armed.difference_update(crossed)
        # Only one boost message may wait behind a higher-priority warning.
        queued = self.pending_boost
        if queued and queued[0] in LIMITS and level > LIMITS[queued[0]] + EPS:
            self.pending_boost = None
        if locked != was_locked:
            key = "BOOST_OFF" if locked else "BOOST_ON"
            self.pending_boost = (key, now + 3) if warnings[key] else None
        elif not locked and crossed:
            self.pending_boost = (eligible[0], now + 2.5) if eligible else None

    def pop_boost(self):
        key, _ = self.pending_boost
        self.pending_boost = None
        return key
