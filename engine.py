"""Rootnote deterministic feature-flag reproduction and counterfactual minimization."""
from __future__ import annotations
from dataclasses import dataclass
from itertools import combinations, product
from datetime import datetime, timezone
from pathlib import Path
import json

DEFAULT_FLAGS = {"checkout_v2": True, "payment_route": "beta", "fraud_guard": False, "retry_enabled": True}
BASELINE = {"checkout_v2": False, "payment_route": "stable", "fraud_guard": True, "retry_enabled": False}
OPTIONS = {"checkout_v2": [False, True], "payment_route": ["stable", "beta"], "fraud_guard": [False, True], "retry_enabled": [False, True]}


def checkout(flags: dict) -> dict:
    """Deterministic example application. No real payments occur."""
    if flags["checkout_v2"] and flags["payment_route"] == "beta" and not flags["fraud_guard"]:
        return {"ok": False, "code": "CHECKOUT-502", "message": "Beta checkout dispatched without fraud guard; payment rejected", "latency_ms": 880}
    if flags["checkout_v2"] and flags["payment_route"] == "beta" and flags["retry_enabled"]:
        return {"ok": True, "code": "CHECKOUT-200", "message": "Payment accepted after retry", "latency_ms": 310}
    return {"ok": True, "code": "CHECKOUT-200", "message": "Payment accepted", "latency_ms": 170}


def validate_flags(flags: dict) -> dict:
    if set(flags) != set(DEFAULT_FLAGS):
        raise ValueError("Flag set must contain exactly: " + ", ".join(DEFAULT_FLAGS))
    for name, val in flags.items():
        if val not in OPTIONS[name] or type(val) != type(BASELINE[name]):
            raise ValueError(f"Invalid value for {name}: {val!r}")
    return flags


def record(flags: dict, *, source="fixture", identity="demo-customer-17") -> dict:
    flags = validate_flags(dict(flags))
    return {"schema_version": 1, "source": source, "identity": identity,
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "flags": flags, "observed_result": checkout(flags),
            "notice": "Synthetic demonstration; not a production incident"}


def investigate(snapshot: dict) -> dict:
    """Exact minimal failure-inducing changes relative to healthy baseline, for <= 4 flags."""
    flags = validate_flags(snapshot["flags"])
    observed = checkout(flags)
    baseline_result = checkout(BASELINE)
    changed = [k for k in DEFAULT_FLAGS if flags[k] != BASELINE[k]]
    trials = []
    minimal = []
    for n in range(len(changed)+1):
        for keys in combinations(changed, n):
            cfg = dict(BASELINE)
            for key in keys:
                cfg[key] = flags[key]
            result = checkout(cfg)
            failure = not result["ok"]
            trials.append({"changes": list(keys), "flags": cfg, "failed": failure, "code": result["code"]})
            if failure and not any(set(x).issubset(set(keys)) for x in minimal):
                minimal.append(list(keys))
    repair_candidates = []
    for key in changed:
        cfg = dict(flags)
        cfg[key] = BASELINE[key]
        result = checkout(cfg)
        repair_candidates.append({"change": key, "from": flags[key], "to": BASELINE[key],
                                  "resolved": result["ok"], "code": result["code"]})
    return {"snapshot": snapshot, "baseline": BASELINE, "baseline_result": baseline_result,
            "observed": observed, "reproduced": observed == snapshot.get("observed_result"),
            "minimal_failure_sets": minimal, "trials": trials,
            "repair_candidates": repair_candidates,
            "runs": len(trials)+len(repair_candidates),
            "method": "Exhaustive combinations of captured differences relative to fixed healthy baseline; exact only in sample application",
            "limitations": "Correlation under a deterministic test fixture does not prove real-world production causality."}



def compare_states(healthy: dict, failing: dict) -> dict:
    """An actual diff: changes and behavioral evidence, never a causal claim."""
    a=validate_flags(dict(healthy))
    b=validate_flags(dict(failing))
    return {"healthy_result": checkout(a), "failing_result": checkout(b),
            "differences": [{"flag":k,"healthy":a[k],"failing":b[k],
                             "changed":a[k]!=b[k]} for k in DEFAULT_FLAGS],
            "changed_count":sum(a[k]!=b[k] for k in DEFAULT_FLAGS),
            "outcome_changed":checkout(a)["ok"]!=checkout(b)["ok"]}


def verify_repairs(snapshot: dict, baseline: dict | None = None) -> dict:
    """Find minimum reversible changes from failing snapshot to a verified healthy baseline.

    Exhaustively explores every subset of differing flags in the included four-flag
    deterministic app. Reports all minimum-cardinality repairs, plus an explicit
    'not reproduced' status when there was no failure.
    """
    flags=validate_flags(dict(snapshot["flags"]))
    healthy=validate_flags(dict(baseline or BASELINE))
    observed=checkout(flags)
    healthy_result=checkout(healthy)
    changed=[k for k in DEFAULT_FLAGS if flags[k]!=healthy[k]]
    diff=compare_states(healthy, flags)
    fixes=[]
    attempted=[]
    if not observed['ok'] and healthy_result['ok']:
        for n in range(1,len(changed)+1):
            for subset in combinations(changed,n):
                test=dict(flags)
                for k in subset: test[k]=healthy[k]
                result=checkout(test)
                attempt={'reverted':list(subset),'result':result,'repaired':result['ok']}
                attempted.append(attempt)
                if result['ok']:
                    fixes.append({'changes':[{'flag':k,'from':flags[k],'to':healthy[k]} for k in subset],
                                  'verified_result':result,'configuration':test})
            if fixes: break
    if observed['ok']: status='not_failing'
    elif not healthy_result['ok']: status='invalid_healthy_reference'
    elif not fixes: status='no_repair_with_reference'
    else: status='repairs_verified_in_sample'
    return {'status':status,'comparison':diff,'minimum_repairs':fixes,
            'attempts':attempted,'attempt_count':len(attempted),
            'scope':'Deterministic four-flag sample application; no live changes applied'}


def create_regression_test(snapshot:dict, healthy:dict|None=None)->str:
    """Create a self-contained stdlib unittest with failure and repair assertions."""
    flags=validate_flags(dict(snapshot['flags']))
    reference=validate_flags(dict(healthy or BASELINE))
    data=repr(flags)
    healthy_data=repr(reference)
    return (
        '"""Generated by Rootnote. Deterministic sample tests."""\n'
        'import unittest\nfrom engine import checkout, verify_repairs\n'
        f'FAILING = {data}\nHEALTHY = {healthy_data}\n'
        'class IncidentRegression(unittest.TestCase):\n'
        '    def test_captured_state_reproduces_failure(self):\n'
        '        self.assertFalse(checkout(FAILING)["ok"])\n'
        '    def test_known_healthy_reference_passes(self):\n'
        '        self.assertTrue(checkout(HEALTHY)["ok"])\n'
        '    def test_each_minimum_single_change_repair(self):\n'
        '        repairs = verify_repairs({"flags": FAILING}, HEALTHY)["minimum_repairs"]\n'
        '        self.assertTrue(repairs)\n'
        '        for repair in repairs:\n'
        '            with self.subTest(changes=repair["changes"]):\n'
        '                self.assertTrue(checkout(repair["configuration"])["ok"])\n'
    )


def complete_investigation(snapshot: dict, reference:dict|None=None) -> dict:
    result=investigate(snapshot)
    result['root_cause_diff']=verify_repairs(snapshot,reference)
    result['conclusion']='Candidate failure-inducing conditions verified in the included deterministic fixture; not a production root-cause proof.'
    return result

def as_json(data):
    return json.dumps(data, indent=2, sort_keys=True)
