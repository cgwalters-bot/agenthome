"""Opt-in model bumps; stdlib only. No network is used by offline checks."""

import argparse
import copy
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import re
import signal
import sys
from typing import NamedTuple
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
CATALOG = "https://models.dev/api.json"
OPENAI = "https://developers.openai.com/api/docs/models"
ANTHROPIC = "https://platform.claude.com/docs/en/models/overview"
MAX_BYTES = 16 * 1024 * 1024
MAX_PROBES = 8
MAX_RUNTIME_SECONDS = 600
FILES = ("prompt-tiers.json", "opencode/opencode.json",
         "opencode/opencode-runner.json", "roles/opencode/eval-tiered.json")


def mask_comments(text):
    # Only full-line comments are supported. Keep offsets and line endings.
    return re.sub(r"(?<![^\r\n])[^\S\r\n]*//[^\r\n]*", lambda m: " " * len(m[0]), text)


def jsonc(text):
    return json.loads(mask_comments(text))


class Member(NamedTuple):
    key_start: int
    start: int
    end: int
    value: object


class ModelEdits:
    """Find decoded object members, then splice only their original source spans."""

    def __init__(self, text):
        self.text = text
        self.clean = mask_comments(text)
        self.data = json.loads(self.clean)
        self.decoder = json.JSONDecoder()
        self.edits = []
        self.whitespace = re.compile(r"[ \t\r\n]*")

    def members(self, start=0):
        def skip(pos):
            return self.whitespace.match(self.clean, pos).end()

        start = skip(start)
        result = {}
        if self.clean[start] != "{":
            return result
        pos = skip(start + 1)
        while self.clean[pos] != "}":
            key, key_end = self.decoder.raw_decode(self.clean, pos)
            value_start = skip(skip(key_end) + 1)  # past the colon
            value, end = self.decoder.raw_decode(self.clean, value_start)
            result[key] = Member(pos, value_start, end, value)
            pos = skip(end)
            if self.clean[pos] == ",":
                pos = skip(pos + 1)
        return result

    def at(self, *path):
        start = 0
        for key in path:
            member = self.members(start).get(key)
            if member is None:
                return {}
            start = member.start
        return self.members(start)

    def select(self, members, keys, replacements):
        for key in keys:
            if key not in members:
                continue
            _, start, end, value = members[key]
            if isinstance(value, str) and value.startswith("praxis/"):
                new = replacements.get(value.removeprefix("praxis/"))
                if new is not None:
                    self.edits.append((start, end, json.dumps("praxis/" + new)))

    def insert_before(self, member, key, value):
        start = member.key_start
        line_start = max(self.text.rfind("\n", 0, start), self.text.rfind("\r", 0, start)) + 1
        indent = self.text[line_start:start]
        separator = " "
        if line_start and not indent.strip(" \t"):
            eol = "\r\n" if self.text[:line_start].endswith("\r\n") else self.text[line_start - 1]
            separator = eol + indent
        self.edits.append((start, start, f"{json.dumps(key)}: {json.dumps(value)},{separator}"))

    def render(self):
        text = self.text
        for start, end, replacement in sorted(self.edits, reverse=True):
            text = text[:start] + replacement + text[end:]
        return text


class NoAuthenticatedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, *args, **kwargs):
        # A broker login redirect must not send the run token to another origin.
        raise ValueError("authenticated broker redirects are not allowed")


@contextmanager
def deadline(seconds):
    """Bound the Linux CLI even if an SSE peer keeps its socket alive."""
    def expired(signum, frame):
        raise TimeoutError("model discovery exceeded its runtime budget")

    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def fetch(url, token=None, payload=None):
    headers = {"User-Agent": "agenthome-model-discovery/1"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()
    request = urllib.request.Request(url, headers=headers, data=data)
    opener = urllib.request.build_opener(NoAuthenticatedRedirect()) if token else urllib.request.build_opener()
    with opener.open(request, timeout=60) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("source exceeds 16 MiB")
    return body.decode()


def identity(model):
    """Only stable, numbered families; no previews, dated aliases or specials."""
    match = re.fullmatch(r"gpt-(\d+(?:\.\d+)?)-(astra|sol|luna)", model)
    if match:
        version = tuple(map(int, match[1].split(".")))
        return "openai", match[2], version if len(version) == 2 else version + (0,)
    match = re.fullmatch(r"claude-(fable|opus|sonnet|haiku)-(\d+)-(\d+)", model)
    if match:
        return "anthropic", match[1], (int(match[2]), int(match[3]))
    raise ValueError(f"unsupported model family: {model}")


def candidates(tiers, catalog):
    result = []
    for entry in tiers["pools"]["praxis"].values():
        if entry["model"] is None:
            continue
        old = entry["model"].removeprefix("praxis/")
        provider, family, version = identity(old)
        for model in catalog[provider]["models"]:
            try:
                p, f, v = identity(model)
            except ValueError:
                continue
            if (p, f) == (provider, family) and v > version:
                result.append((old, model))
    # Newest first; bounded probes prevent an expanding catalog causing unbounded spend.
    return sorted(set(result), key=lambda pair: (identity(pair[1])[2], pair[1]), reverse=True)


def probe(base, token, model):
    body = fetch(base + "/responses", token, {
        "model": model, "input": [{"role": "user", "content": "Reply OK."}],
        "store": False, "stream": True, "max_output_tokens": 16,
        "reasoning": {"effort": "low"},
    })
    for line in body.splitlines():
        if line.startswith("data: {"):
            event = json.loads(line[6:])
            response = event.get("response", {})
            if (event.get("type") == "response.completed"
                    and response.get("status") == "completed"
                    and response.get("model") == model):
                return True
    return False


def live(tiers):
    # Explicit environment settings, never a checked-in endpoint or credential.
    base = os.environ["BROKER_BASE_URL"].rstrip("/")
    token = os.environ["BROKER_API_KEY"]
    catalog = json.loads(fetch(CATALOG))
    docs = {"openai": fetch(OPENAI + ".md"), "anthropic": fetch(ANTHROPIC)}
    pairs = candidates(tiers, catalog)
    served = []
    method = "GET /models"
    try:
        listing = json.loads(fetch(base + "/models", token))
        served = [entry["id"] for entry in listing["data"]]
    except urllib.error.HTTPError as error:
        if error.code not in (404, 405):
            raise
        method = "POST /responses: completed, matching model ID"
        if len(pairs) > MAX_PROBES:
            raise ValueError("more than 8 candidates; inspect catalog before probing")
        for _, model in pairs:
            try:
                if probe(base, token, model):
                    served.append(model)
            except urllib.error.HTTPError as error:
                if error.code not in (400, 404):
                    raise
                print(f"unavailable: {model} (HTTP {error.code})", file=sys.stderr)
    pages = {}
    for _, model in pairs:
        if model in served and identity(model)[0] == "openai":
            pages[model] = fetch(OPENAI + "/" + model + ".md")
    return {"catalog": catalog, "docs": docs, "pages": pages,
            "broker": {"method": method, "models": served}}


def metadata(model, sources):
    provider = identity(model)[0]
    if model not in sources["docs"][provider]:
        raise ValueError(f"{model}: absent from provider model overview")
    record = sources["catalog"][provider]["models"][model]
    cost = {key: record["cost"][key] for key in ("input", "output", "cache_read", "cache_write")}
    limits = {key: record["limit"][key] for key in ("context", "output")}
    limits["input"] = record["limit"].get("input", limits["context"] - limits["output"])
    for value in cost.values():
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{model}: invalid price")
    if not all(type(v) is int and v > 0 for v in limits.values()):
        raise ValueError(f"{model}: invalid limits")
    source = CATALOG
    if provider == "openai":
        page = sources["pages"][model]
        for label, key in (("Input", "input"), ("Output", "output"),
                           ("Cached input", "cache_read"), ("Cache writes", "cache_write")):
            match = re.search(r"\| " + label + r" \| \$([\d.]+) \|", page)
            if not match or float(match[1]) != cost[key]:
                raise ValueError(f"{model}: unconfirmed {key} price")
        for pattern, key in ((r"([\d,]+) context window", "context"),
                             (r"Maximum input tokens: ([\d,]+)", "input"),
                             (r"([\d,]+) max output tokens", "output")):
            match = re.search(pattern, page)
            if not match or int(match[1].replace(",", "")) != limits[key]:
                raise ValueError(f"{model}: unconfirmed {key} limit")
        source = OPENAI + "/" + model + ".md"
    return {"cost": cost, "provider_limit": limits, "source": source,
            "cross_check": CATALOG, "broker": sources["broker"]["method"]}


def effective_limits(limit):
    # Without an input cap, use context as the upper bound on input.
    return {"context": limit["context"], "output": limit["output"],
            "input": limit.get("input", limit["context"])}


def compaction_budget(limit):
    # OpenCode 1.18.35 defaults: an explicit input cap uses a 20k reserve;
    # otherwise compaction leaves room for the default output cap (at most 32k).
    # https://github.com/anomalyco/opencode/blob/v1.18.35/packages/opencode/src/session/overflow.ts
    output = limit["output"]
    if "input" in limit:
        return max(0, limit["input"] - min(output, 20_000))
    return max(0, limit["context"] - min(output, 32_000))


def changes(root, sources):
    original = {name: (root / name).read_bytes().decode("utf-8") for name in FILES}
    texts = original.copy()
    tiers = ModelEdits(original[FILES[0]])
    config = ModelEdits(original[FILES[1]])
    definitions = config.data["provider"]["praxis"]["models"]
    definition_members = config.at("provider", "praxis", "models")
    added_evidence = {}
    additions = {}
    replacements = {}
    outgoing_by_successor = {}
    for old, new in candidates(tiers.data, sources["catalog"]):
        if old in replacements or new not in sources["broker"]["models"]:
            continue
        replacements[old] = new
        outgoing_by_successor.setdefault(new, []).append(old)

    # Plan each successor once against the original definitions. All tiers
    # sharing it must keep their caps, regardless of candidate tie order.
    for new, outgoing in outgoing_by_successor.items():
        outgoing = sorted(outgoing)
        facts = metadata(new, sources)
        # The broker meters cache creation as plain input, not provider cache writes.
        cost = facts["cost"] | {"cache_write": facts["cost"]["input"]}
        limits = [definitions[old]["limit"] for old in outgoing]
        local_caps = [effective_limits(limit) for limit in limits]
        caps = {k: min(v, *(limit[k] for limit in local_caps)) for k, v in facts["provider_limit"].items()}
        budget = min(map(compaction_budget, limits))
        required_includes = {}
        for old in outgoing:
            include = (definitions[old].get("options") or {}).get("include")
            if isinstance(include, list) and "reasoning.encrypted_content" in include:
                required_includes[old] = include
        template = next(iter(required_includes), outgoing[0])
        if new in definitions:
            entry = definitions[new]
            if entry.get("id", new) != new:
                raise ValueError(f"{new}: preinstalled definition has a different API ID")
            if entry.get("cost") != cost:
                raise ValueError(f"{new}: preinstalled definition differs from verified cost")
            if any(type(v) is not int or not 0 < v <= caps[k]
                   for k, v in effective_limits(entry["limit"]).items()) or compaction_budget(entry["limit"]) > budget:
                raise ValueError(f"{new}: preinstalled definition exceeds the bump's caps")
        else:
            previous = definitions[template]
            entry = copy.deepcopy(previous)
            if "id" in entry:
                entry["id"] = new
            entry["cost"] = cost
            implicit = {k: v for k, v in caps.items() if k != "input"}
            if ("input" not in previous["limit"] and caps["input"] >= caps["context"]
                    and compaction_budget(implicit) <= budget):
                entry["limit"] = implicit
            else:
                # For an explicit cap, lower input by exactly the excess usable
                # budget rather than switching an implicit cap to context alone.
                caps["input"] -= max(0, compaction_budget(caps) - budget)
                entry["limit"] = caps
            config.insert_before(definition_members[template], new, entry)
            additions[new] = entry
        if any((entry.get("options") or {}).get("include") != include
               for include in required_includes.values()):
            raise ValueError(f"{new}: successor definition does not preserve encrypted reasoning")
        facts["configured_limit"] = entry["limit"]
        facts["cache_write_policy"] = "broker meters cache creation as plain input"
        facts["previous"] = template
        added_evidence[new] = facts
    if not replacements:
        return {}
    for tier in tiers.at("pools", "praxis").values():
        tiers.select(tiers.members(tier.start), ("model",), replacements)
    texts[FILES[0]] = tiers.render()
    for name in FILES[1:]:
        document = config if name == FILES[1] else ModelEdits(original[name])
        document.select(document.members(), ("model", "small_model"), replacements)
        for agent in document.at("agent").values():
            document.select(document.members(agent.start), ("model",), replacements)
        texts[name] = document.render()
    if jsonc(texts[FILES[1]])["provider"]["praxis"]["models"] != definitions | additions:
        raise ValueError("model selection update changed a model definition")

    if added_evidence:
        name = "tools/model-sources.json"
        path = root / name
        original[name] = path.read_bytes().decode("utf-8") if path.exists() else "{}"
        evidence = json.loads(original[name]) | added_evidence
        texts[name] = json.dumps(evidence, indent=2, sort_keys=True) + "\n"
    return {name: text for name, text in texts.items() if original[name] != text}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write proposed bumps (default: preview)")
    parser.add_argument("--fixtures", type=Path, help="offline recorded source bundle instead of network")
    args = parser.parse_args()
    try:
        with deadline(MAX_RUNTIME_SECONDS):
            tiers = jsonc((ROOT / FILES[0]).read_text())
            sources = json.loads(args.fixtures.read_text()) if args.fixtures else live(tiers)
            updates = changes(ROOT, sources)
        for name, text in updates.items():
            if args.write:
                (ROOT / name).write_bytes(text.encode("utf-8"))
        print(("Updated: " if args.write else "Would update: ") + ", ".join(updates) if updates else "No model bumps.")
    except (ValueError, KeyError, OSError) as error:
        # Do not print request objects, credential-bearing URLs or response bodies.
        print(f"Model discovery failed ({type(error).__name__}); check source schema and broker environment.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
