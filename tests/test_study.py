import copy
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from experiments.access import activate, mock, token, validate_bundle, check_history
from experiments.study import run, frozen_version
from experiments.study_core import Decision, schedule, verify_model
from experiments.study_report import audit, report
from experiments.train_sources import build
from peerdas.governance import encoded, fingerprint, software
from peerdas.network import local_stores, request
from peerdas.publisher import publish
from peerdas.sampler import sample_round
from peerdas.selection import (PEERS, SCENES, SEEDS, WARM, select, vector, workload)
from peerdas.topology import targets, holders
from fabric.check import check


def fixture(block):
    records = {}
    for scene in SCENES:
        for seed in SEEDS:
            group = records[f"{scene}/{seed}"] = {}
            for c, p in enumerate(PEERS):
                group[p] = []
                for slot in range(-WARM,0):
                    delay, fail = workload(scene,seed,slot,p,c)
                    group[p].append([slot,delay+2,not fail])
    return dict(block_id=block, reporter="Org1MSP", records=records, source="loopback",
                software=software())


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = build()

    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(os.environ, PEERDAS_KEY="unit-lab",
                                        PEERDAS_READER="testOnlyReaderForThisTemporaryLab"))
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.peers = stack.enter_context(local_stores(guarded=True))
        self.manifest = publish(self.peers)
        self.block = self.manifest["block_id"]
        self.bundle = mock(fixture(self.block))
        self.plan = dict(study=2, kind="pilot", machines=1, commit="unit", software=software(),
                         node_id=7594, blobs=1, codec="synthetic-v1", deadline_ms=180,
                         rounds_planned=2, block_id=self.block, model_id=fingerprint(self.model),
                         bundle_id=fingerprint(self.bundle), matrix_id=fingerprint(list(schedule())))

    def test_no_future_and_no_seed_overlap(self):
        self.assertEqual(len(set(schedule())),180)
        with self.assertRaises(ValueError):
            vector([(0,25,True)],0)
        model = copy.deepcopy(self.model)
        model["train_seeds"].append(101)
        with self.assertRaises(ValueError):
            verify_model(model)
        self.assertEqual(workload("lan",101,0,"P1",82),(0,False))
        from peerdas.selection import trajectory
        baseline = workload("markov",101,5,"P1",82)
        trajectory.cache_clear()
        self.assertEqual(baseline,workload("markov",101,5,"P1",82))
        self.assertEqual(trajectory("shock",303,"P1")[25+WARM],3)
        self.assertEqual(trajectory("shock",303,"P1")[50+WARM],0)
        for scene in SCENES:
            self.assertEqual(len([key for key in schedule() if key[0]==scene]),36)

    def test_release_pin_and_git_guards(self):
        pin = fingerprint(dict(software=software(),model=fingerprint(self.model)))
        with patch.object(Path,"exists",return_value=True), self.assertRaises(ValueError):
            frozen_version(True,pin,self.model)
        with patch.object(Path,"exists",return_value=False):
            self.assertEqual(frozen_version(True,pin,self.model),"release-"+pin)
            with self.assertRaises(ValueError):
                frozen_version(True,pin,dict(self.model,tree={"risk":1.0}))

    def test_bad_primary_then_both_invalid(self):
        activate(self.peers,self.bundle)
        for bad in ({"P1"},{"P1","P2"}):
            def altered(url, **kwargs):
                payload=request(url,**kwargs)
                if url.endswith("/82") and any(url.startswith(self.peers[p]+"/") for p in bad):
                    return payload[:-1]
                return payload
            with patch("peerdas.sampler.request",side_effect=altered), ThreadPoolExecutor(16) as pool:
                row=sample_round(pool,self.peers,self.manifest,targets(),0,101,"lan",50,1200,
                                 routes={str(c):list(holders(c)) for c in targets()},reader=token())
            self.assertEqual(row["missing"],[82] if "P2" in bad else [])
            col=[e for e in row["events"] if e["column"]==82]
            self.assertEqual([e["error"] for e in col],["invalid","invalid" if "P2" in bad else ""])

    def test_history_validation_and_cold_start(self):
        with self.assertRaises(ValueError):
            validate_bundle(self.bundle, formal=True)
        local, shared, chain = [Decision(self.model,self.bundle,("markov",x,101))
                                for x in ("joint","shared","ledger")]
        self.assertFalse(local.nodes["P1"])
        self.assertEqual(len(chain.nodes["P1"]),WARM)
        self.assertEqual(shared.choose(0,targets()),chain.choose(0,targets()))
        self.bundle["history"]["records"]["markov/101"]["P0"][0][0] = 1
        with self.assertRaises(ValueError):
            check_history(self.bundle["history"])

    def test_model_uses_history_not_node_name(self):
        a = [(t,25,True) for t in range(-10,0)]
        b = [(t,390,False) for t in range(-10,0)]
        orders = []
        for left,right in ((a,b),(b,a)):
            routes, scores = select("joint",self.model["tree"],{"P1":left,"P2":right},
                                    0,101,[82],["P1","P2"])
            self.assertNotEqual(scores["P1"], scores["P2"])
            orders.append(routes["82"])
        self.assertEqual(orders[0],orders[1][::-1])

    def test_access_and_rollback(self):
        url = self.peers["P1"]+"/column/"+self.block+"/82"
        with self.assertRaises(HTTPError) as denied:
            request(url, reader=token())
        self.assertEqual(denied.exception.code,403)
        denied.exception.close()
        evidence = activate(self.peers,self.bundle)
        self.assertEqual(len(evidence["checks"]),24)
        self.assertEqual(evidence["traces"][1]["routes"]["82"], ["P2"])
        self.assertEqual(evidence["traces"][2]["requests"], 0)
        with self.assertRaises(HTTPError) as old:
            request(self.peers["P1"]+"/policy",encoded(self.bundle["policies"][0]))
        old.exception.close()
        self.assertEqual(len(request(url,reader=token())),2048)
        with self.assertRaises(HTTPError) as wrong:
            request(url, reader="wrong")
        wrong.exception.close()

    def test_restricted_source_and_denied_column(self):
        for allowed in (["P0","P2"],["P0"],[]):
            routes,_ = select("joint",self.model["tree"],{p:[] for p in PEERS},0,101,
                              targets(),allowed)
            self.assertEqual(routes["82"], ["P2"] if "P2" in allowed else [])
            for col,pair in routes.items():
                self.assertEqual(set(pair),set(holders(int(col))).intersection(allowed))
        with ThreadPoolExecutor(16) as pool:
            row = sample_round(pool,self.peers,self.manifest,targets(),0,101,"lan",50,180,
                               routes=routes,reader=token())
        self.assertEqual((row["requests"],row["valid_count"]),(0,0))

    def test_resumption_and_integrity(self):
        access = activate(self.peers,self.bundle)
        (self.root/"access.json").write_bytes(encoded(access))
        self.plan["access_id"] = fingerprint(access)
        args = self.root,self.peers,self.plan,self.model,self.bundle,1
        def interrupt(*a, **kwargs):
            if a[4]==1:
                raise KeyboardInterrupt()
            return sample_round(*a, **kwargs)
        with patch("experiments.study_core.sample_round", side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt):
                run(*args)
        run(*args)
        runs, info = audit(self.root)
        self.assertEqual((len(runs),len(info["excluded"])),(1,1))
        report(self.root)
        check(self.root/"pilot-report"/"evidence.json")
        self.assertTrue((self.root/"pilot-report"/"paired.csv").exists())
        key,rows = next(iter(runs.items()))
        rows[0]["routes"]["82"].reverse()
        path = self.root/"logs"/(rows[0]["run_id"]+".jsonl")
        path.write_bytes(b"".join(encoded(r)+b"\n" for r in rows))
        with self.assertRaisesRegex(ValueError,"digest"):
            audit(self.root)
        entries = [json.loads(s) for s in (self.root/"index.jsonl").read_bytes().splitlines()]
        entries[-1]["sha256"] = sha256(path.read_bytes()).hexdigest()
        (self.root/"index.jsonl").write_bytes(b"".join(encoded(e)+b"\n" for e in entries))
        with self.assertRaises(ValueError):
            audit(self.root)
