#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs the jobs of the CI workflow (ci.yml: the portal, the apps, core, the tools, dev/, the repository's rules) as
GitHub runs them, inside the container tools/ci-local.sh starts: Python
3.12, each job (and each entry of a matrix) in its own environment with only what that job installs. Tests that
pass in the suite's full venv on a newer Python can still fail in CI; this shows it before the push.

    tools/ci-local.sh [--list] [--all] [--workers N] [job[/matrix value] ...]
    e.g.  tools/ci-local.sh pytest/apps/fan pytest/tools

Without job names it runs what the push would run on GitHub: the workflows whose push paths match a file that
differs from origin/main (the commits not pushed yet and the changes not committed), and of ci.yml the jobs its plan
job names for those files (tools/ci_matrix.py plan: the test folders, installer tests and jobs of what changed).
--all runs every job of every workflow; so does a checkout without origin/main. Job names run those jobs, whatever
changed.

The jobs come from the workflows themselves, so a new app in the matrix or a new installer step is run without
changing this; a matrix a plan job reads from the repository's folders (tools/ci_matrix.py, fromJSON(needs.plan.outputs.x))
is read the same way here, by running that job's steps.
What cannot run here is reported, not hidden: a job for another system (windows-latest), apt-get steps (the image
has those packages) and actions/cache (its folder is kept in ~/.cache/ps5-bazzite-ci-local instead). The work happens on a
copy of the checkout with every change staged, as a commit would have it; logs go to the cache folder."""

from __future__ import annotations

import concurrent.futures
import contextlib
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

SRC = Path(os.environ.get("CI_LOCAL_SRC", "/src"))          # the checkout, read-only
WORK = Path(os.environ.get("CI_LOCAL_WORK", "/tmp/ci-local-work"))   # the copy the jobs run in
CACHE = Path(os.environ.get("CI_LOCAL_CACHE", "/cache"))     # venvs, pip's cache, logs: kept between runs
WORKFLOWS = (("ci.yml", ""),)                               # each workflow run here, with the prefix of its job names
COPY_EXCLUDES = (".venv*", "target", "site", "__pycache__", ".pytest_cache", "dist", "node_modules")
SHELL = ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c"]      # GitHub's shell for run steps on Linux
CACHE_KEY = ".ci-local-key"                                 # in a cache step's folder: the key that filled it
EXPR = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")
NEEDS = re.compile(r"^\$\{\{\s*fromJSON\(needs\.(\w[\w-]*)\.outputs\.(\w+)\)\s*\}\}$")   # a plan job's output
OUTPUT = re.compile(r"needs\.(\w[\w-]*)\.outputs\.(\w+)")
CONDITION = re.compile(r"^needs\.(\w[\w-]*)\.outputs\.(\w+)\s*(==|!=)\s*'([^']*)'$")      # a job's if
USED = ".last-used"                  # in a venv: when a job last took it (tools/clean_caches.py reads it)
WORKER_MB = 1536                    # the free memory a job running beside others is given: default_workers
_venv_locks: dict[str, threading.Lock] = {}
_locks_lock = threading.Lock()


@dataclass
class Job:
    name: str                           # "pytest/tools", "shell"
    spec: dict
    matrix: dict = field(default_factory=dict)
    needs: dict = field(default_factory=dict)       # the outputs of the jobs it needs: {"plan": {"docs": True}}

    @property
    def runs_here(self) -> bool:
        return "ubuntu" in str(self.spec.get("runs-on", ""))

    @property
    def compiles(self) -> bool:
        """A job that builds with cargo: a compiler per core, each with its own memory. It runs alone."""
        return any(re.search(r"\b(cargo|maturin)\b", str(step.get("run", ""))) for step in self.spec.get("steps", []))

    @property
    def own_copy(self) -> bool:
        """A job that runs the installer tests: it gets a copy of its own, as on GitHub each job has its own
        checkout. The installers copy an app's folder with tar, which stops when another job writes in it (owner,
        28-11-2026: xenia.sh's tar said ". file changed as we read it" while the xenia tests ran beside it)."""
        return any(re.search(r'\bbash\s+"?tools/installer-tests/', str(step.get("run", "")))
                   for step in self.spec.get("steps", []))


@dataclass
class Result:
    job: str
    ok: bool
    seconds: float
    failed_step: str = ""
    tail: str = ""
    notes: list[str] = field(default_factory=list)
    skipped: bool = False               # a job for another system: neither passed nor failed


def job_outputs(jobs: dict, name: str, root: Path, base: str = "") -> dict[str, object]:
    """The outputs of the job *name* as its steps write them to $GITHUB_OUTPUT (key=value lines), run here in
    *root*: the plan job of ci.yml, which reads the matrix from the repository's folders and keeps it to what
    differs from *base* (tools/ci_matrix.py plan; without a base, everything). A value that is JSON is parsed, as
    fromJSON would."""
    found: dict[str, object] = {}
    job = Job(name, jobs[name])
    with tempfile.NamedTemporaryFile("w+", encoding="utf-8", prefix="ci-local-outputs-") as output:   # not in root:
        for step in jobs[name].get("steps", []):                                          # the checkout is read-only
            if "run" in step:
                env = {k: expand(v, job, base) for k, v in (step.get("env") or {}).items()}
                subprocess.run([*SHELL, str(step["run"])], cwd=root, check=True,
                               env=dict(os.environ, GITHUB_OUTPUT=output.name, **env), stdout=subprocess.DEVNULL)
        output.seek(0)
        for line in output.read().splitlines():
            key, _, value = line.partition("=")
            try:
                found[key] = json.loads(value)
            except ValueError:
                found[key] = value
    return found


def output_text(value: object) -> str:
    """An output as an expression gives it: true, not True; a list as its JSON."""
    return value if isinstance(value, str) else json.dumps(value)


def load_jobs(workflow: Path, prefix: str = "", root: Path | None = None, base: str = "") -> list[Job]:
    """Every job of the workflow, a matrix job once per combination ("pytest/apps/fan"), *prefix* before each name.
    A matrix given as ${{ fromJSON(needs.plan.outputs.dirs) }} is the plan job's output, read by running it in
    *root* (the workflow's checkout when not given) against *base*; a job whose if compares such an output
    (needs.plan.outputs.docs == 'true') is left out when it is false, as GitHub skips it."""
    jobs = []
    specs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
    root = root or workflow.resolve().parents[2]
    outputs: dict[str, dict[str, object]] = {}

    def of(plan: str) -> dict[str, object]:
        if plan not in outputs:
            outputs[plan] = job_outputs(specs, plan, root, base)
        return outputs[plan]

    for name, spec in specs.items():
        if condition := CONDITION.match(str(spec.get("if", "")).strip()):
            plan, out, operator, wanted = condition.groups()
            if (output_text(of(plan).get(out, "")) == wanted) != (operator == "=="):
                continue
        needs = {plan: of(plan) for plan, _ in OUTPUT.findall(str(spec))}
        matrix = dict((spec.get("strategy") or {}).get("matrix") or {})
        for key, value in matrix.items():
            if isinstance(value, str) and (ref := NEEDS.match(value.strip())):
                plan, out = ref.groups()
                matrix[key] = of(plan).get(out, [])
        keys = [k for k, v in matrix.items() if isinstance(v, list)]
        if not keys:
            jobs.append(Job(prefix + name, spec, needs=needs))
            continue
        for values in itertools.product(*(matrix[k] for k in keys)):
            combo = dict(zip(keys, values))
            jobs.append(Job(f"{prefix}{name}/{'/'.join(str(v) for v in values)}", spec, combo, needs))
    return jobs


def all_jobs(src: Path = SRC, changed: list[str] | None = None, root: Path | None = None,
             base: str = "") -> list[Job]:
    """The jobs of every workflow run here (WORKFLOWS), in that order; with *changed* (the files a push changes) only
    those of the workflows that push starts (runs_for), and with *base* only the jobs their plan job names for what
    differs from it in *root*."""
    return [job for name, prefix in workflows(src, changed)
            for job in load_jobs(src / ".github" / "workflows" / name, prefix, root, base)]


def workflows(src: Path = SRC, changed: list[str] | None = None) -> list[tuple[str, str]]:
    """The workflows of WORKFLOWS a push changing *changed* starts on GitHub; every one when *changed* is None."""
    return [(name, prefix) for name, prefix in WORKFLOWS
            if changed is None or runs_for(src / ".github" / "workflows" / name, changed)]


def runs_for(workflow: Path, changed: list[str]) -> bool:
    """Whether a push changing the files *changed* starts *workflow*: it has no push paths filter, or one of its
    patterns matches one of the files (GitHub's globs: * within a folder, ** across folders)."""
    spec = yaml.safe_load(workflow.read_text(encoding="utf-8"))
    push = (spec.get("on", spec.get(True)) or {}).get("push") or {}     # PyYAML reads the key on as True
    patterns = push.get("paths") if isinstance(push, dict) else None
    if not patterns:
        return True
    return any(glob_match(pattern, path) for pattern in patterns for path in changed)


def glob_match(pattern: str, path: str) -> bool:
    regex = "".join(".*" if part == "**" else "[^/]*" if part == "*" else re.escape(part)
                    for part in re.split(r"(\*\*|\*)", pattern))
    return re.fullmatch(regex, path) is not None


def changed_files(base: str) -> list[str] | None:
    """The files the copy (every change staged) differs in from *base*, origin/main: what the push changes, with
    what is not committed yet. None without a base: every workflow runs."""
    if not base:
        return None
    diff = subprocess.run(["git", "diff", "--name-only", "--cached", base], cwd=WORK, capture_output=True, text=True)
    return diff.stdout.split() if diff.returncode == 0 else None


def expand(text: str, job: Job, base: str) -> str:
    """The ${{ }} expressions the workflows use: matrix values, and the base commit of check_manifest
    (origin/main)."""
    def value(m: re.Match) -> str:
        expr = m.group(1)
        if expr.startswith("matrix.") and " " not in expr:
            return str(job.matrix.get(expr.removeprefix("matrix."), ""))
        if output := OUTPUT.fullmatch(expr):
            return output_text(job.needs.get(output[1], {}).get(output[2], ""))
        if "github.event" in expr and ("before" in expr or "base.sha" in expr):
            return base
        if expr.startswith("hashFiles"):
            return hash_files(expr)
        if expr.startswith("runner."):
            return "local"
        return ""
    return EXPR.sub(value, str(text))


def hash_files(expr: str) -> str:
    """hashFiles('a', 'b/**'): one hash of the files the patterns name in the copy, so a cache key changes with
    them as on GitHub."""
    digest = hashlib.sha256()
    for pattern in re.findall(r"'([^']*)'", expr):
        for path in sorted(WORK.glob(pattern)):
            if path.is_file():
                digest.update(path.read_bytes())
    return digest.hexdigest()


def requirement_files(text: str, folder: Path) -> list[Path]:
    """The requirement files a pip line installs, with the files they include (-r), for the venv's key."""
    found, todo = [], [folder / m for m in re.findall(r"-r\s+(\S+)", text)]
    while todo:
        path = todo.pop()
        if path in found or not path.is_file():
            continue
        found.append(path)
        todo += [path.parent / m for m in re.findall(r"^\s*-r\s+(\S+)", path.read_text(encoding="utf-8"), re.M)]
    return found


def venv_lock(venv: Path) -> threading.Lock:
    """The lock of a venv: held while it is made and while a step installs into it."""
    with _locks_lock:
        return _venv_locks.setdefault(venv.name, threading.Lock())


def run_step(run: str, venv: Path, workdir: Path, env: dict) -> subprocess.CompletedProcess:
    """A step's commands. A step that installs has the venv to itself: jobs with the same requirements share it,
    and two pips writing the same files at once left one without a file it had just written (pytest/apps/bluetooth,
    11-12-2026). The second pip then finds everything installed."""
    lock = venv_lock(venv) if "pip install" in run else contextlib.nullcontext()
    with lock:
        return subprocess.run([*SHELL, run], cwd=workdir, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors="replace")


def venv_for(job: Job, steps: list[dict], base: str) -> Path:
    """A venv per set of requirements: reused while they stay the same, so a package dropped from them cannot
    linger and hide a missing dependency (as the full venv did)."""
    key = hashlib.sha256()
    workdir = WORK / expand((job.spec.get("defaults") or {}).get("run", {}).get("working-directory", "."), job, base)
    for step in steps:
        run = expand(step.get("run", ""), job, base)
        if "pip install" in run:
            key.update(run.encode())
            folder = WORK / expand(step.get("working-directory", ""), job, base) if step.get("working-directory") \
                else workdir
            for path in requirement_files(run, folder):
                key.update(path.read_bytes())
    venv = CACHE / "venvs" / key.hexdigest()[:16]
    with venv_lock(venv):                   # jobs with the same requirements share it: made once
        if not (venv / "bin" / "python").exists():
            shutil.rmtree(venv, ignore_errors=True)
            subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        (venv / USED).touch()               # used now: tools/clean_caches.py removes a venv a week after its last use
    return venv


def cache_of(step_id: str, steps: list[dict], job: Job, base: str) -> tuple[Path, str] | None:
    """The folder and the key of the actions/cache step with this id."""
    for step in steps:
        if step.get("id") == step_id and "cache" in str(step.get("uses", "")):
            given = step.get("with") or {}
            path = expand(given.get("path", ""), job, base).replace("~", str(Path.home()), 1)
            return Path(path), expand(given.get("key", ""), job, base)
    return None


def cache_hit(folder: Path, key: str) -> bool:
    """A hit as on GitHub: the folder was filled under this key. A folder filled under another key (the files
    its hashFiles names changed since) is a miss, and so is one without a key."""
    stamp = folder / CACHE_KEY
    return stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == key


def keep_in_cache(step: dict, job: Job, base: str, root: Path) -> None:
    """The folders in the checkout that an actions/cache step keeps (apps/remoteplay/native/target), linked to a
    folder of their own in CACHE/kept: the copy is made new for every run, and without them cargo built every crate
    again each time (owner, 28-11-2026: the native job took 50 s alone after the other jobs). A folder kept under
    another key starts empty, as GitHub restores nothing when the key changes, so each job keeps one folder per path.
    A path in the home folder (~) is kept as it is."""
    given = step.get("with") or {}
    key = expand(given.get("key", ""), job, base)
    for line in expand(given.get("path", ""), job, base).splitlines():
        path = line.strip()
        if not path or path.startswith(("~", "/")):
            continue
        kept = CACHE / "kept" / job.name.replace("/", "_") / path
        if not cache_hit(kept, key):
            shutil.rmtree(kept, ignore_errors=True)
            kept.mkdir(parents=True)
            (kept / CACHE_KEY).write_text(key + "\n", encoding="utf-8")
        target = root / path
        if target.is_symlink() or target.is_file():
            target.unlink()
        elif target.exists():
            shutil.rmtree(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(kept, target_is_directory=True)


def run_job(job: Job, base: str, root: Path | None = None) -> Result:
    """The job's steps, run in *root*: the copy WORK when not given."""
    started = time.monotonic()
    root = root or WORK
    steps = job.spec.get("steps", [])
    if not job.runs_here:
        return Result(job.name, True, 0, notes=[f"not run here: needs {job.spec.get('runs-on')}"], skipped=True)
    venv = venv_for(job, steps, base)
    log_path = CACHE / "logs" / (job.name.replace("/", "_") + ".log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    defaults = (job.spec.get("defaults") or {}).get("run", {})
    outputs = log_path.with_suffix(".outputs")             # $GITHUB_OUTPUT: a plan job writes its matrix there
    outputs.write_text("", encoding="utf-8")
    env = dict(os.environ, PATH=f"{venv}/bin:{os.environ['PATH']}", VIRTUAL_ENV=str(venv),
               PIP_CACHE_DIR=str(CACHE / "pip"), CI="true", GITHUB_ACTIONS="true", GITHUB_OUTPUT=str(outputs))
    env.update({k: expand(v, job, base) for k, v in (job.spec.get("env") or {}).items()})
    result = Result(job.name, True, 0)
    with log_path.open("w", encoding="utf-8") as log:
        for number, step in enumerate(steps, 1):
            label = step.get("name") or step.get("uses") or str(step.get("run", "")).splitlines()[0]
            if "uses" in step:
                if "cache" in step["uses"]:
                    keep_in_cache(step, job, base, root)
                    result.notes.append(f"{label}: kept in ~/.cache/ps5-bazzite-ci-local")
                continue                            # checkout: the copy; setup-python: the image's 3.12
            condition = str(step.get("if", ""))
            hit = re.search(r"steps\.(\S+?)\.outputs\.cache-hit\s*!=\s*'true'", condition)
            cached = cache_of(hit.group(1), steps, job, base) if hit else None
            if cached and cache_hit(*cached):
                continue
            run = expand(step["run"], job, base)
            if "apt-get" in run:
                continue                            # the image has these packages
            workdir = root / expand(step.get("working-directory") or defaults.get("working-directory", "."), job,
                                    base)
            step_env = dict(env, **{k: expand(v, job, base) for k, v in (step.get("env") or {}).items()})
            log.write(f"\n===== {number}. {label} (in {workdir.relative_to(root)})\n{run}\n")
            log.flush()
            proc = run_step(run, venv, workdir, step_env)
            log.write(proc.stdout)
            if proc.returncode != 0:
                result.ok, result.failed_step = False, label
                result.tail = "\n".join(proc.stdout.rstrip().splitlines()[-25:])
                break
            if cached:                              # the step filled the cache: the next run with this key skips it
                cached[0].mkdir(parents=True, exist_ok=True)
                (cached[0] / CACHE_KEY).write_text(cached[1] + "\n", encoding="utf-8")
    result.seconds = time.monotonic() - started
    return result


def prepare_copy() -> str:
    """The checkout copied to WORK with every change staged, as the commit would have it; returns origin/main."""
    for old in (WORK, own_copies()):
        if old.exists():
            shutil.rmtree(old)
    WORK.parent.mkdir(parents=True, exist_ok=True)
    excludes = [f"--exclude={pattern}" for pattern in COPY_EXCLUDES]
    subprocess.run(["rsync", "-a", "--delete", *excludes, f"{SRC}/", f"{WORK}/"], check=True)
    subprocess.run(["git", "add", "-A"], cwd=WORK, check=True)
    base = subprocess.run(["git", "rev-parse", "origin/main"], cwd=WORK, capture_output=True, text=True)
    return base.stdout.strip() if base.returncode == 0 else ""


def own_copies() -> Path:
    """The folder of the copies of the jobs that get one of their own, beside WORK."""
    return WORK.with_name(WORK.name + "-own")


def own_copy(job: Job) -> Path:
    """A copy of WORK for *job* alone (Job.own_copy), made before any job runs, so no job's files are in it. It
    keeps the folder's name and the git index with every change staged."""
    copy = own_copies() / job.name.replace("/", "_") / WORK.name
    copy.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["rsync", "-a", "--delete", f"{WORK}/", f"{copy}/"], check=True)
    return copy


def selected(jobs: list[Job], wanted: list[str]) -> list[Job]:
    if not wanted:
        return jobs
    """A job by its full name (pytest/tools), or every entry of a job by the job's name (pytest)."""
    return [j for j in jobs if any(j.name == w or j.name.split("/", 1)[0] == w for w in wanted)]


def free_memory() -> int:
    """The memory programs can still get, in MiB (MemAvailable); 0 when the system does not say."""
    try:
        found = re.search(r"^MemAvailable:\s+(\d+) kB", Path("/proc/meminfo").read_text(encoding="utf-8"), re.M)
    except OSError:
        return 0
    return int(found.group(1)) // 1024 if found else 0


def default_workers(cpus: int, free: int) -> int:
    """The jobs that run at a time: half the cores, and no more than the free memory carries (WORKER_MB each),
    never under two. On a computer short of memory six jobs side by side crashed at random, in rustc and in Qt
    (owner, 20-11-2026); each job passed when it ran alone."""
    by_cores = max(2, cpus // 2)
    return max(2, min(by_cores, free // WORKER_MB)) if free else by_cores


def main(argv: list[str]) -> int:
    workers = default_workers(os.cpu_count() or 4, free_memory())
    if "--workers" in argv:
        i = argv.index("--workers")
        workers, argv = int(argv[i + 1]), argv[:i] + argv[i + 2:]
    every = "--all" in argv
    argv = [a for a in argv if a != "--all"]
    if "--list" in argv:
        jobs = all_jobs()
        print("\n".join(j.name + ("" if j.runs_here else f"   (not here: {j.spec.get('runs-on')})") for j in jobs))
        return 0
    base = prepare_copy()
    changed = None if every or argv else changed_files(base)
    names = [name for name, _ in workflows(SRC, changed)]
    # The plan job of a workflow names the jobs of what changed; --all and job names take every job.
    jobs = selected(all_jobs(SRC, changed, WORK, "" if every or argv else base), argv)
    if not jobs:
        print(f"no job matches {' '.join(argv)}; tools/ci-local.sh --list shows them" if argv else
              "nothing to run: this push changes no file a CI workflow runs for", file=sys.stderr)
        return 2 if argv else 0
    print(f"{len(jobs)} jobs from {' and '.join(names)}, {workers} at a time, on Python {sys.version.split()[0]}",
          flush=True)
    if left := [name for name, _ in WORKFLOWS if name not in names]:
        print(f"not run: {', '.join(left)}, which this push does not start on GitHub (--all runs them)", flush=True)
    results: list[Result] = []
    # A job that compiles runs after the others, alone: beside them its compilers ran the machine short of memory
    # and one crashed (owner, 20-11-2026: rustc's SIGSEGV in a crate that builds when the job runs alone).
    light, heavy = [j for j in jobs if not j.compiles], [j for j in jobs if j.compiles]
    roots = {j.name: own_copy(j) for j in jobs if j.own_copy and j.runs_here}
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        # Each job's line as it ends (owner, 28-11-2026): in the list's order a long job held back the lines of the
        # jobs after it, and they came at once.
        futures = [pool.submit(run_job, j, base, roots.get(j.name)) for j in light]
        for result in itertools.chain((f.result() for f in concurrent.futures.as_completed(futures)),
                                      (run_job(j, base, roots.get(j.name)) for j in heavy)):
            results.append(result)
            mark = "skip" if result.skipped else "ok  " if result.ok else "FAIL"
            print(f"  {mark} {result.job:45s} {result.seconds:6.1f} s"
                  + (f"   {'; '.join(result.notes)}" if result.notes else ""), flush=True)
    failed = [r for r in results if not r.ok]
    ran = [r for r in results if not r.skipped]
    for r in failed:
        print(f"\n===== {r.job}: {r.failed_step}\n{r.tail}")
    skipped = len(results) - len(ran)
    print(f"\n{len(ran) - len(failed)} of {len(ran)} jobs passed" + (f", {skipped} not run here" if skipped else "")
          + f"; logs in {os.environ.get('CI_LOCAL_HOST_LOGS', CACHE / 'logs')}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
