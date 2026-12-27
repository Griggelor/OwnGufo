"""Bounded summaries of Gufo 4da5cd87 component-cache-v1 log observations.

See runtime/cache/retention.{hpp,cpp}, serving/text/component_cache_support.hpp
and ComponentTextCache::Lease::Capture. No checkpoint IDs are logged here, so
neither conversation attribution nor a count of lost prefix tokens is possible.
"""
import re
from copy import deepcopy

_ACTION = ("admitted", "refused", "removed", "touched")
_REASON = ("captured", "byte_capacity", "record_capacity", "exact_replacement",
           "edited_tail", "capture_failure", "cancelled", "invalid", "explicit", "shutdown")
_PURPOSE = ("retry", "history", "continuation", "branch_point")
_ALLOWED = ({0}, {1, 2, 5, 6, 7}, {1, 2, 3, 4, 8, 9}, {8})
_BACKING = ("backing_committed_bytes", "backing_surrendered_bytes",
            "backing_lent_bytes", "backing_capacity_bytes")
_LIMITS = {"none", "host_reserve", "commit_reserve", "host_free_floor",
           "own_share", "device_heap_reserve"}


def _uint(value):
    if not re.fullmatch(r"0|[1-9][0-9]{0,19}", value) or int(value) >= 1 << 64:
        raise ValueError
    return int(value)


def _count(data, group, key):
    bucket = data.setdefault(group, {})
    bucket[key] = bucket.get(key, 0) + 1


class Retention:
    def __init__(self, context):
        if type(context) is not int or context < 1:
            raise ValueError("Invalid context")
        self.context = context
        self.data = {}
        self.invalid = 0

    def observe(self, line):
        if "event=retention" not in line and "event=capture_refused" not in line:
            return
        pairs = re.findall(r"(?:^|\s)(\w+)=(\S*)", line)
        if not any(k == "event" and v in ("retention", "capture_refused") for k, v in pairs):
            return
        fields = dict(pairs)
        try:
            if len(fields) != len(pairs) or fields.get("schema") != "component-cache-v1":
                raise ValueError
            tokens = _uint(fields["tokens"])
            if tokens > self.context:
                raise ValueError
            if fields["event"] == "retention":
                self._retention(fields, tokens)
            else:
                self._capture(fields, tokens)
        except (KeyError, ValueError):
            self.invalid += 1

    def _retention(self, f, tokens):
        action, reason, purpose, rank, freed, ledger = (
            _uint(f[k]) for k in ("action", "reason", "purpose", "rank",
                                  "unique_bytes_freed", "ledger_bytes"))
        if (action >= len(_ACTION) or reason not in _ALLOWED[action]
                or purpose >= len(_PURPOSE) or rank > 3 or (action != 2 and freed)
                or (action == 1 and rank != (0, 1, 3, 3)[purpose])
                or (not tokens and not (action == 1 and reason in (6, 7)))):
            raise ValueError
        data = self.data
        _count(data, "actions", _ACTION[action])
        data["max_observed_ledger_bytes"] = max(ledger, data.get("max_observed_ledger_bytes", 0))
        if action == 1:
            _count(data, "refusal_reasons", _REASON[reason])
        if action != 2:
            return
        _count(data, "removal_reasons", _REASON[reason])
        if reason in (1, 2):
            # Erase reports positive ledger deltas, not physical RAM released.
            pressure = data.setdefault("capacity_removals", dict(
                count=0, max_boundary_tokens=0, ledger_drop_bytes=0, zero_drop=0))
            pressure["count"] += 1
            pressure["max_boundary_tokens"] = max(pressure["max_boundary_tokens"], tokens)
            pressure["ledger_drop_bytes"] += freed
            pressure["zero_drop"] += int(freed == 0)
            _count(pressure, "purposes", _PURPOSE[purpose])
            _count(pressure, "ranks", str(rank))

    def _capture(self, f, tokens):
        reason, site = f["reason"], f["site"]
        size, budget, requested, ledger = (
            _uint(f[k]) for k in ("bytes", "budget_bytes", "requested_bytes", "ledger_ram_bytes"))
        if (not tokens or reason not in ("ram_off", "over_budget", "byte_capacity")
                or (reason == "ram_off") != (budget == 0)
                or (budget and (reason == "over_budget") != (size > budget))
                or site not in ("ram", "disk_step", "not_persisted", "metadata",
                                "pending_full", "staging", "other")
                or (site in ("ram", "disk_step") and reason != "byte_capacity")
                or (site == "ram" and requested != size)
                or (site in ("not_persisted", "disk_step", "other") and requested)):
            raise ValueError
        limit = f.get("backing_limited")
        if limit is not None or any(k in f for k in _BACKING):
            if limit not in _LIMITS:
                raise ValueError
            for key in _BACKING:
                _uint(f[key])
        # These refusals precede publication. Do not combine with policy refusals.
        data = self.data.setdefault("capture_refused", {})
        _count(data, "reasons", reason)
        _count(data, "sites", site)
        if limit is not None:
            _count(data, "backing_limits", limit)
        data["max_ledger_ram_bytes"] = max(ledger, data.get("max_ledger_ram_bytes", 0))

    def report(self):
        """Valid observations only. Missing groups provide no evidence of activity."""
        status = "invalid" if self.invalid else "observed" if self.data else "absent"
        return dict(status=status, invalid_rows=self.invalid, **deepcopy(self.data))
