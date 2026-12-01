"""Offline model discovery with recorded source excerpts; never contacts inference."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest
from unittest import mock
import urllib.error

sys.dont_write_bytecode = True
import check_config

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("discover_models", ROOT / "tools/discover_models.py")
models = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(models)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.sources = json.loads((ROOT / "tests/fixtures/model-discovery.json").read_text())
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        baseline = json.loads((ROOT / "tests/fixtures/model-baseline.json").read_text())
        for name, text in baseline.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        (self.root / "tools").mkdir()
        self.script = self.root / "tools/discover_models.py"
        shutil.copyfile(ROOT / "tools/discover_models.py", self.script)

    def write_bump(self, seed="0"):
        result = subprocess.run(
            [sys.executable, "-B", str(self.script), "--fixtures",
             str(ROOT / "tests/fixtures/model-discovery.json"), "--write"],
            cwd=self.root, env=os.environ | {"PYTHONHASHSEED": seed},
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def snapshot(self):
        return {name: (self.root / name).read_bytes().decode()
                for name in (*models.FILES, "tools/model-sources.json")}

    def assert_noop_replay(self, after, seed="0"):
        self.assertEqual(self.write_bump(seed), "No model bumps.")
        self.assertEqual(self.snapshot(), after)

    def test_recorded_bump_and_noop(self):
        path = "opencode/opencode.json"
        before = (self.root / path).read_text().replace("\n", "\r\n")
        (self.root / path).write_bytes(before.encode("utf-8"))
        self.assertTrue(self.write_bump().startswith("Updated: "))
        updates = self.snapshot()
        config = models.jsonc(updates[path])
        installed = config["provider"]["praxis"]["models"]
        previous = models.jsonc(before)["provider"]["praxis"]["models"]
        self.assertEqual(set(installed), set(previous) | {"gpt-6.2-astra", "gpt-6.2-sol"})
        for model, entry in previous.items():
            self.assertEqual(installed[model], entry)
            line = next(line for line in before.splitlines(keepends=True)
                        if line.lstrip().startswith(f'"{model}":'))
            self.assertIn(line, updates[path].splitlines(keepends=True))
        astra = installed["gpt-6.2-astra"]
        self.assertEqual(astra["cost"], {"input": 8, "output": 40, "cache_read": 0.4, "cache_write": 8})
        self.assertEqual(astra["limit"], {"context": 200000, "input": 200000, "output": 128000})
        self.assertEqual(astra["options"], previous["gpt-6-astra"]["options"])
        pools = models.jsonc(updates["prompt-tiers.json"])["pools"]
        self.assertEqual(pools["praxis"], {
            "astra": {"model": "praxis/gpt-6.2-astra", "fallback": "sol"},
            "sol": {"model": "praxis/gpt-6.2-sol", "fallback": "luna"},
            "luna": {"model": "praxis/gpt-6-luna", "fallback": None},
            "terra": {"model": None, "fallback": "sol"},
        })
        self.assertEqual(pools["pinned"], {"sol": {"model": "praxis/gpt-6.1-sol", "fallback": None}})
        self.assertEqual(config["model"], "praxis/gpt-6.2-sol")
        self.assertEqual(config["small_model"], "praxis/gpt-6-luna")
        runner = models.jsonc(updates["opencode/opencode-runner.json"])
        self.assertEqual(runner["agent"]["general"]["model"], "praxis/gpt-6.2-sol")
        roles = models.jsonc(updates["roles/opencode/eval-tiered.json"])["agent"]
        self.assertEqual(roles, {
            "role-review": {"model": "praxis/gpt-6.2-sol", "description": "praxis/gpt-6.1-sol"},
            "role-explore": {"model": "praxis/gpt-6-luna"},
        })
        evidence = json.loads(updates["tools/model-sources.json"])
        self.assertEqual(evidence["gpt-6.2-astra"]["cost"]["cache_write"], 10)
        self.assertEqual(evidence["gpt-6.2-sol"]["cost"]["cache_write"], 2.5)
        self.assert_noop_replay(updates)

    def test_shared_successor_intersects_caps_before_writing(self):
        configured = self.root / models.FILES[1]
        tiers = self.root / models.FILES[0]
        successor = "gpt-6.2-sol"
        old = "gpt-6.1-sol"
        second = "gpt-6-sol"
        before = models.jsonc(configured.read_text())
        definitions = before["provider"]["praxis"]["models"]
        definitions[second] = {"cost": definitions[old]["cost"],
                               "limit": {"context": 100000, "output": 65536}}
        tier_data = models.jsonc(tiers.read_text())
        tier_data["pools"]["praxis"]["second-sol"] = {"model": f"praxis/{second}", "fallback": None}
        baseline = {name: (self.root / name).read_text() for name in models.FILES}
        baseline[models.FILES[0]] = json.dumps(tier_data)
        baseline[models.FILES[1]] = json.dumps(before)
        after = None
        for seed in ("0", "1"):
            with self.subTest(seed=seed):
                for name, text in baseline.items():
                    (self.root / name).write_text(text)
                (self.root / "tools/model-sources.json").unlink(missing_ok=True)
                self.assertTrue(self.write_bump(seed).startswith("Updated: "))
                snapshot = self.snapshot()
                installed = models.jsonc(snapshot[models.FILES[1]])["provider"]["praxis"]["models"]
                self.assertEqual(set(installed) - set(definitions), {successor, "gpt-6.2-astra"})
                self.assertEqual({key: installed[key] for key in definitions}, definitions)
                limit = installed[successor]["limit"]
                self.assertEqual(limit, {"context": 100000, "input": 88000, "output": 65536})
                # OpenCode's default reserve is 20k with input, 32k here without it.
                self.assertEqual(limit["input"] - 20000, definitions[second]["limit"]["context"] - 32000)
                self.assertEqual(installed[successor]["options"], definitions[old]["options"])
                evidence = json.loads(snapshot["tools/model-sources.json"])
                self.assertEqual(evidence[successor]["configured_limit"], installed[successor]["limit"])
                pools = models.jsonc(snapshot[models.FILES[0]])["pools"]
                for tier in ("sol", "second-sol"):
                    self.assertEqual(pools["praxis"][tier]["model"], f"praxis/{successor}")
                self.assertEqual(pools["pinned"], tier_data["pools"]["pinned"])
                self.assert_noop_replay(snapshot, seed)
                if after is not None:
                    self.assertEqual(snapshot, after)
                after = snapshot

    def test_decoded_selector_paths_preserve_other_bytes(self):
        old, new = 'praxis/gpt-6.1-sol', 'praxis/gpt-6.2-sol'
        tier_path, _, runner_path, roles_path = models.FILES
        expected = {}
        for name, before, after in (
            (tier_path,
             r'{"pools": {"pr\u0061xis": {"sol": {"mo\u0064el": "praxis\/gpt-6.1-sol"}}, '
             r'"pinned": {"sol": {"model": "praxis/gpt-6.1-sol"}}}}',
             r'{"pools": {"pr\u0061xis": {"sol": {"mo\u0064el": "praxis/gpt-6.2-sol"}}, '
             r'"pinned": {"sol": {"model": "praxis/gpt-6.1-sol"}}}}'),
            (runner_path,
             r'{"ag\u0065nt": {"general": {"mo\u0064el" : "%s", "options": {"model": "%s"}}}}' % (old, old),
             r'{"ag\u0065nt": {"general": {"mo\u0064el" : "%s", "options": {"model": "%s"}}}}' % (new, old)),
            (roles_path,
             r'{"agent": {"role-review": {"model": "%s", "description": "\"model\": \"%s\""}}}' % (old, old),
             r'{"agent": {"role-review": {"model": "%s", "description": "\"model\": \"%s\""}}}' % (new, old)),
        ):
            comment = f'  // "model": "{old}"\r\n'
            (self.root / name).write_bytes((comment + before + '\r\n').encode())
            expected[name] = comment + after + '\r\n'

        updates = models.changes(self.root, self.sources)
        for name, text in expected.items():
            with self.subTest(name=name):
                self.assertEqual(updates[name], text)

    def test_escaped_multiline_definition_with_explicit_id(self):
        path = self.root / "opencode/opencode.json"
        old_definition = '"gpt-6.1-sol": { "cost"'
        escaped = r'"gpt-6.1-\u0073ol": {' + '\n          "id": "gpt-6.1-sol",\n          "cost"'
        before = path.read_text().replace(old_definition, escaped)
        self.assertIn(escaped, before)
        path.write_text(before)
        updated = models.changes(self.root, self.sources)["opencode/opencode.json"]
        self.assertIn(escaped, updated)
        installed = models.jsonc(updated)["provider"]["praxis"]["models"]
        self.assertEqual(installed["gpt-6.1-sol"]["id"], "gpt-6.1-sol")
        self.assertEqual(installed["gpt-6.2-sol"]["id"], "gpt-6.2-sol")

    def test_unserved_and_preview_models_are_not_added(self):
        self.sources["broker"]["models"] = []
        self.sources["catalog"]["openai"]["models"]["gpt-9-sol-preview"] = {}
        self.assertEqual(models.changes(self.root, self.sources), {})

    def test_preinstalled_successors_are_selected_without_rewriting_definitions(self):
        path = "opencode/opencode.json"
        first = models.changes(self.root, self.sources)
        preinstalled = first[path].replace('"model": "praxis/gpt-6.2-sol"',
                                           '"model": "praxis/gpt-6.1-sol"')
        (self.root / path).write_text(preinstalled)
        updates = models.changes(self.root, self.sources)
        self.assertEqual(updates[path], first[path])
        evidence = json.loads(updates["tools/model-sources.json"])
        self.assertEqual(evidence, json.loads(first["tools/model-sources.json"]))

        line = next(line for line in preinstalled.splitlines() if line.lstrip().startswith('"gpt-6.2-sol":'))
        capped = line.replace('"gpt-6.2-sol": {', '"gpt-6.2-sol": {"id": "gpt-6.2-sol",').replace("200000", "100000")
        (self.root / path).write_text(preinstalled.replace(line, capped))
        updates = models.changes(self.root, self.sources)
        self.assertIn(capped, updates[path])
        evidence = json.loads(updates["tools/model-sources.json"])
        self.assertEqual(evidence["gpt-6.2-sol"]["configured_limit"]["context"], 100000)

        aliased = line.replace('"gpt-6.2-sol": {', '"gpt-6.2-sol": {"id": "gpt-6.1-sol",')
        (self.root / path).write_text(preinstalled.replace(line, aliased))
        with self.assertRaisesRegex(ValueError, "preinstalled definition has a different API ID"):
            models.changes(self.root, self.sources)

        expanded = preinstalled.replace(line, line.replace("200000", "300000"))
        (self.root / path).write_text(expanded)
        with self.assertRaisesRegex(ValueError, "preinstalled definition exceeds"):
            models.changes(self.root, self.sources)

    def test_incompatible_preinstalled_successor_is_not_promoted(self):
        path = self.root / "opencode/opencode.json"
        preinstalled = models.changes(self.root, self.sources)["opencode/opencode.json"]
        outgoing = next(line for line in preinstalled.splitlines() if line.lstrip().startswith('"gpt-6.1-sol":'))
        successor = next(line for line in preinstalled.splitlines() if line.lstrip().startswith('"gpt-6.2-sol":'))
        for original, proposed, message in (
            (outgoing, successor.replace('"cache_write": 2', '"cache_write": 123'), "differs from verified cost"),
            (outgoing.replace('"input": 200000, ', ''), successor.replace('"input": 200000', '"input": 250000'),
             "exceeds the bump's caps"),
            (outgoing.replace('"input": 200000, ', ''), successor.replace('"input": 200000', '"input": 195000'),
             "exceeds the bump's caps"),
            (outgoing.replace('"input": 200000', '"input": 100000'), successor.replace('"input": 200000, ', ''),
             "exceeds the bump's caps"),
            (outgoing, successor.replace(', "options": {"include": ["reasoning.encrypted_content"]}', ''),
             "does not preserve encrypted reasoning"),
        ):
            with self.subTest(proposed=proposed):
                path.write_text(preinstalled.replace(outgoing, original).replace(successor, proposed))
                with self.assertRaisesRegex(ValueError, message):
                    models.changes(self.root, self.sources)

    def sol_successor_sources(self, new):
        template = "gpt-6.2-sol"
        sources = copy.deepcopy(self.sources)
        catalog = sources["catalog"]["openai"]["models"]
        catalog[new] = catalog.pop(template)
        sources["broker"]["models"] = [new]
        sources["docs"]["openai"] = new
        sources["pages"][new] = sources["pages"][template].replace(template, new)
        return sources

    def test_subsequent_bump_is_independent_of_recorded_generation(self):
        first = models.changes(self.root, self.sources)
        for name, text in first.items():
            (self.root / name).write_text(text)
        sources = self.sol_successor_sources("gpt-6.3-sol")
        updates = models.changes(self.root, sources)
        self.assertEqual(models.jsonc(updates["prompt-tiers.json"])["pools"]["praxis"]["sol"]["model"], "praxis/gpt-6.3-sol")
        path = "opencode/opencode.json"
        before = models.jsonc(first[path])["provider"]["praxis"]["models"]
        after = models.jsonc(updates[path])["provider"]["praxis"]["models"]
        self.assertEqual(after, {**before, "gpt-6.3-sol": before["gpt-6.2-sol"]})
        sources_path = "tools/model-sources.json"
        self.assertEqual(json.loads(updates[sources_path])["gpt-6.2-sol"],
                         json.loads(first[sources_path])["gpt-6.2-sol"])
        for name, text in updates.items():
            (self.root / name).write_text(text)
        self.assertEqual(models.changes(self.root, sources), {})

    def test_bumped_repository_configuration_passes_validation(self):
        tiers = models.jsonc((ROOT / "prompt-tiers.json").read_text())
        current = tiers["pools"]["praxis"]["sol"]["model"].removeprefix("praxis/")
        _, _, (major, minor) = models.identity(current)
        successor = f"gpt-{major}.{minor + 1}-sol"
        updates = models.changes(ROOT, self.sol_successor_sources(successor))
        self.assertIn("prompt-tiers.json", updates)

        read = check_config.read
        with mock.patch.object(check_config, "read", side_effect=lambda p: updates[p] if p in updates else read(p)):
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(check_config.ConfigurationTests)
            result = unittest.TestResult()
            suite.run(result)
        self.assertEqual(result.failures + result.errors, [])

    def test_authenticated_redirect_is_rejected_before_following(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                self.send_response(302)
                self.send_header("Location", "/redirected")
                self.end_headers()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with self.assertRaisesRegex(ValueError, "redirects are not allowed"):
                models.fetch(f"http://127.0.0.1:{server.server_port}/models", "fixture-token")
            self.assertEqual(seen, ["/models"])
        finally:
            server.shutdown()
            thread.join()
            server.server_close()

    def test_runtime_deadline_interrupts_blocking_work(self):
        with self.assertRaises(TimeoutError):
            with models.deadline(0.02):
                time.sleep(1)

    def test_unconfirmed_and_invalid_metadata_fail_without_writing(self):
        before = (self.root / "opencode/opencode.json").read_text()
        for field, value in (("input", -1), ("output", float("nan")), ("cache_read", 7)):
            with self.subTest(field=field):
                sources = copy.deepcopy(self.sources)
                sources["catalog"]["openai"]["models"]["gpt-6.2-sol"]["cost"][field] = value
                with self.assertRaises(ValueError):
                    models.changes(self.root, sources)
                self.assertEqual((self.root / "opencode/opencode.json").read_text(), before)

    def test_numeric_version_order_and_same_family_only(self):
        tiers = {"pools": {"praxis": {"sol": {"model": "praxis/gpt-6.2-sol"}}}}
        catalog = {"openai": {"models": {"gpt-6.10-sol": {}, "gpt-6.3-sol": {}, "gpt-7-astra": {}}}}
        self.assertEqual(models.candidates(tiers, catalog), [("gpt-6.2-sol", "gpt-6.10-sol"), ("gpt-6.2-sol", "gpt-6.3-sol")])

    def test_claude_family_mapping_without_inventing_tiers(self):
        self.assertEqual(models.identity("claude-fable-5-2"), ("anthropic", "fable", (5, 2)))
        facts = models.metadata("claude-fable-5-2", self.sources)
        self.assertEqual(facts["provider_limit"]["input"], 872000)
        tiers = {"pools": {"praxis": {"fable": {"model": "praxis/claude-fable-5-1"}}}}
        self.assertEqual(models.candidates(tiers, self.sources["catalog"]), [("claude-fable-5-1", "claude-fable-5-2")])

    def test_probe_requires_completed_matching_model(self):
        for status, model, expected in (("completed", "gpt-6.2-sol", True), ("failed", "gpt-6.2-sol", False), ("completed", "other", False)):
            event = {"type": "response.completed", "response": {"model": model, "status": status}}
            with mock.patch.object(models, "fetch", return_value="data: " + json.dumps(event)):
                self.assertEqual(models.probe("http://inference.invalid/v1", "unused", "gpt-6.2-sol"), expected)

    def test_listing_and_probe_fallback(self):
        tiers = models.jsonc((self.root / "prompt-tiers.json").read_text())

        def fetch(url, token=None, payload=None):
            if url == models.CATALOG:
                return json.dumps(self.sources["catalog"])
            if url.endswith("/models"):
                error = urllib.error.HTTPError(url, 404, "missing", {}, None)
                self.addCleanup(error.close)
                raise error
            if url.endswith("/responses"):
                return "data: " + json.dumps({"type": "response.completed", "response": {"status": "completed", "model": payload["model"]}})
            if url == models.OPENAI + ".md":
                return self.sources["docs"]["openai"]
            if url == models.ANTHROPIC:
                return self.sources["docs"]["anthropic"]
            return self.sources["pages"][url.rsplit("/", 1)[1].removesuffix(".md")]

        with mock.patch.dict("os.environ", {"BROKER_BASE_URL": "http://inference.invalid/v1", "BROKER_API_KEY": "unused"}), mock.patch.object(models, "fetch", side_effect=fetch):
            self.assertEqual(set(models.live(tiers)["broker"]["models"]), {"gpt-6.2-astra", "gpt-6.2-sol"})

    def test_listing_does_not_probe_and_auth_errors_fail(self):
        tiers = models.jsonc((self.root / "prompt-tiers.json").read_text())
        for code in (None, 401):
            with self.subTest(code=code):
                def fetch(url, token=None, payload=None):
                    self.assertIsNone(payload)
                    if url == models.CATALOG:
                        return json.dumps(self.sources["catalog"])
                    if url.endswith("/models"):
                        if code:
                            error = urllib.error.HTTPError(url, code, "denied", {}, None)
                            self.addCleanup(error.close)
                            raise error
                        return '{"data": []}'
                    return "overview"

                with mock.patch.dict("os.environ", {"BROKER_BASE_URL": "http://inference.invalid/v1", "BROKER_API_KEY": "unused"}), mock.patch.object(models, "fetch", side_effect=fetch):
                    if code:
                        with self.assertRaises(urllib.error.HTTPError):
                            models.live(tiers)
                    else:
                        self.assertEqual(models.live(tiers)["broker"]["models"], [])

    def test_missing_overview_or_limit_disagreement_fails(self):
        for mutate in (lambda s: s["docs"].update(openai=""),
                       lambda s: s["catalog"]["openai"]["models"]["gpt-6.2-sol"]["limit"].update(output=42)):
            sources = copy.deepcopy(self.sources)
            mutate(sources)
            with self.assertRaises(ValueError):
                models.changes(self.root, sources)


if __name__ == "__main__":
    unittest.main()
