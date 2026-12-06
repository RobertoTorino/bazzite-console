# SPDX-License-Identifier: GPL-3.0-or-later
"""The release tab (owner, 30-10-2026): the whole release as numbered steps in their order, from your own
changes to the portal published (owner: "if I open NRT I want to see exactly what has to be done in their logical
sequence"): Get up to date, Commit your changes, Push them, CI passes, Start new release (with what the release holds
above it), the release on GitHub (Stop or Resume), Device test, Publish (or Not OK), Bring in the pin commit and All
runs finished. Each step says where it stands; only the step to do now has its pill lit (owner: "if that means I have to do 3 actions we
make pills for them that can be clicked"). The logic is flow.py's (current_step, step_states); the window
(main_window.py) holds the command line the commands run in and the GitHub runs the header reads. Above the steps,
an orange banner says when the wiki's Portal Tour is older than the portal (flow.video_reason), with Record new video
now; Start new release waits for it (owner, 15-11-2026: the owner records the video)."""

from __future__ import annotations

import shlex
import sys
import time
from typing import TYPE_CHECKING

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from bazzite_console_core.nexus import RED   # Nexus keeps its red
from bazzite_console_core.theme import GREEN, GREY, ORANGE
from bazzite_console_core.updates import UpdateChecker
from bazzite_console_core.widgets import MetricBox, accent_button

from . import flow
from . import plan as rp
from .parts import StepLog, info_row
from .style import TEAL

if TYPE_CHECKING:
    from .main_window import ReleaseWindow

COLUMNS = ("Release", "Now", "New version", "Why", "Notes")
SEMVER_TIP = ("Breaking. (an entry that starts with it) -> major, Added. -> minor, Fixed. -> patch. auto: worked out "
              "when Start writes the release.")
MARKS = {"done": ("✓", GREEN), "now": ("▶", ORANGE), "failed": ("!", RED), "later": ("", GREY),
         "running": ("⋯", TEAL)}
# The line of the step to do while a command runs (owner, 05-11-2026: Push stayed lit during its two minutes, which
# read as "push again"): what runs, and that its output is on the Commands tab.
RUNNING = {
    "pull": "git pull runs. Its output is on the Commands tab.",
    "commit": "Committing: the version and manifest checks run first, after the list of wiki sections to read "
              "again. Their output is on the Commands tab.",
    "ci": "Run CI again asks GitHub to start the failed jobs again. The output is on the Commands tab.",
    "push": ("Pushing: CI's jobs run here first (on Linux, a couple of minutes), then git push. The output is on the "
             "Commands tab; the step is done when it ends."),
    "start": "The release is committed, pushed and started on GitHub. The output is on the Commands tab.",
    "finish": "git pull runs. Its output is on the Commands tab.",
}
RUNNING_ELSE = "A command runs. Its output is on the Commands tab; the steps go on when it ends."
REJECTED_KEY = "release/rejected"     # "<run url>|<portal tag>" of each Not OK, the newest 20
DEFAULT_MESSAGE = "see changelog"      # the commit message the field starts with (owner, 05-11-2026)
PILLS_PX = 360                        # the pills column of the steps: two pills side by side, or the message field
CLOCK_KEY = "release/clock"           # "<start> <end> <worked> <since>" of the release being made (flow.Clock)
                                      # while it is made
# "<release commit>:<seconds>" of each release timed here, the newest 20 (release/recorded held the times of before,
# waiting included)
RECORDED_KEY = "release/worked"
TIME_BOX_PX = 240                     # each of the three time boxes (owner, 20-11-2026: wider; "9 min 39 s so far"
                                      # filled its box from edge to edge)


class ReleasePage(QWidget):
    """The release: what it holds, and its steps in order, each with its pills."""

    def __init__(self, window: "ReleaseWindow"):
        super().__init__()
        self.release_window = window
        self.rejected_here: dict[str, list[str]] = {}     # Not OK without settings: by run url
        self.push_failed: tuple[str, str] = ("", "")       # HEAD and why, when its last Push ended badly
        self.recorded_here: list[str] = []                 # the releases timed, without settings
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(len(COLUMNS) - 1, QHeaderView.ResizeMode.Stretch)
        self.pull_button = QPushButton("git pull")
        self.pull_button.clicked.connect(self.pull)
        self.commit_message = QLineEdit(DEFAULT_MESSAGE)
        self.commit_message.setPlaceholderText("What these changes do (the commit message)")
        self.commit_message.setMinimumWidth(200)
        self.commit_message.textChanged.connect(self.show_state)
        self.commit_button = accent_button("Commit", "Stage every change and new file and commit them, after the "
                                           "version and manifest checks")
        self.commit_button.clicked.connect(self.commit)
        self.push_button = accent_button("Push", "Push your commits to GitHub: what GitHub has that this checkout "
                                         "lacks comes in under them first, then CI's jobs run here")
        self.push_button.clicked.connect(self.release_window.push)
        self.rerun_ci_button = accent_button("Run CI again", "Start CI's failed jobs on this commit again: for a "
                                             "failure of GitHub's own; when the code is wrong, fix it and commit")
        self.rerun_ci_button.clicked.connect(self.rerun_ci)
        self.start_button = accent_button("Start new release", "Write the release, commit it, push it and start the "
                                          "release on GitHub")
        self.start_button.clicked.connect(self.start)
        # The portal video's banner (owner, 15-11-2026): orange while the wiki's Portal Tour is older than the portal
        self.video_banner = QFrame()
        self.video_banner.setStyleSheet(f"QFrame {{ background:{ORANGE}; border-radius:6px; }}")
        banner = QHBoxLayout(self.video_banner)
        self.video_note = QLabel()
        self.video_note.setWordWrap(True)
        self.video_note.setStyleSheet("color:#1b1b1b; font-weight:700; background:transparent;")
        self.record_button = QPushButton("Record new video now")
        self.record_button.setToolTip(f"Record the wiki's Portal Tour from this checkout ({flow.RECORD_VIDEO}): a few "
                                      "minutes with the voice of Nexus TTS's speech engine, the output on the Commands "
                                      "tab")
        self.record_button.clicked.connect(self.record_video)
        banner.addWidget(self.video_note, 1)
        banner.addWidget(self.record_button)
        self.video_banner.hide()
        self.video_reason = ""                  # why the video must be recorded first; read with the checkout
        # How long the previous release took up to its device test, the one being made and the deviation between
        # the two (owner, 20-11-2026); a deviation over the limit also shows in an orange banner.
        self.time_before = MetricBox("Previous release")
        self.time_now = MetricBox("Current release")
        self.time_deviation = MetricBox("Deviation")
        self.times_row = QWidget()
        boxes = QHBoxLayout(self.times_row)
        boxes.setContentsMargins(0, 0, 0, 0)
        for box in (self.time_before, self.time_now, self.time_deviation):
            box.setMinimumWidth(TIME_BOX_PX)
            boxes.addWidget(box)
        boxes.addStretch(1)
        self.times_row.hide()
        self.slow_banner = QFrame()
        self.slow_banner.setStyleSheet(f"QFrame {{ background:{ORANGE}; border-radius:6px; }}")
        slow = QHBoxLayout(self.slow_banner)
        self.slow_note = QLabel()
        self.slow_note.setWordWrap(True)
        self.slow_note.setStyleSheet("color:#1b1b1b; font-weight:700; background:transparent;")
        slow.addWidget(self.slow_note, 1)
        self.slow_banner.hide()
        self.times: list[flow.ReleaseTime] = []
        self.clock = self.kept_clock()          # the release being made: when its first step was pressed, and its end
        self.clock_sha = ""                     # its release commit, once its run passed
        self.ticking = QTimer(self, interval=1000)      # the Current release box counts while its release is made
        self.ticking.timeout.connect(self.show_times)
        self.time_checker = UpdateChecker(self)
        self.time_checker.finished.connect(self.times_checked)
        self.why_not = QLabel()                 # why Start cannot go yet
        self.why_not.setWordWrap(True)
        self.why_not.setStyleSheet(f"color:{ORANGE}; font-weight:600;")
        self.state = QLabel()                   # where the release on GitHub stands
        self.state.setWordWrap(True)
        self.state.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.state.setOpenExternalLinks(True)
        self.stop_button = QPushButton("Stop run")
        self.stop_button.setToolTip("Stop the release on GitHub (gh run cancel). Safe until a portal is published: "
                                    "the portals see only portal tags")
        self.stop_button.clicked.connect(self.stop_run)
        self.resume_button = accent_button("Resume run", "Start the jobs that failed or were stopped again (gh run "
                                           "rerun --failed): what is out already is skipped, the draft made anew")
        self.resume_button.clicked.connect(self.resume_run)
        self.portal_choice = QComboBox()        # the run's portal draft waiting for its device test
        # Room before the tag (owner, 04-11-2026: this field only, not the theme every app shares)
        self.portal_choice.setStyleSheet("QComboBox { padding-left: 8px; }")
        self.portal_choice.currentIndexChanged.connect(self.show_state)     # Device test follows the draft picked
        self.test_button = accent_button("Device test", "Install the draft portal on this device from GitHub and "
                                         "start it (check-release draft): test it as a user would")
        self.test_button.clicked.connect(self.device_test)
        self.publish_button = accent_button("Publish", "The device test passed: publish the draft, which makes the "
                                            "portal tag; the portals offer it from then on")
        self.publish_button.clicked.connect(self.publish)
        self.reject_button = QPushButton("Not OK")
        self.reject_button.setToolTip("The device test failed: the draft stays unpublished")
        self.reject_button.clicked.connect(self.reject)
        self.finish_button = accent_button("git pull", "Bring in the release's Pin ... commit")
        self.finish_button.clicked.connect(self.pull)
        self.output = StepLog(self, "Nexus release", window.step_wrote)     # shows in Commands
        self.picks: list[flow.Pick] = []
        self.rows: list[tuple[flow.Pick, QComboBox, QLineEdit]] = []
        self.facts = flow.Facts()
        self.head = ""                          # the checkout's HEAD when the steps were read last
        self.ci_waited = ""                     # the HEAD that CI passes was the step to do on: Start follows by itself

        pills = {"pull": [self.pull_button], "commit": [self.commit_message, self.commit_button],
                 "push": [self.push_button], "ci": [self.rerun_ci_button], "start": [self.start_button],
                 "run": [self.stop_button, self.resume_button], "test": [self.portal_choice, self.test_button],
                 "publish": [self.publish_button, self.reject_button], "finish": [self.finish_button],
                 "ready": []}
        steps = QGridLayout()
        steps.setColumnStretch(2, 1)            # the step's line gets the width; the pills keep theirs
        self.marks: dict[str, QLabel] = {}
        self.titles: dict[str, QLabel] = {}
        self.details: dict[str, QLabel] = {}
        for row, (key, title, what) in enumerate(flow.STEPS):
            mark = QLabel()
            mark.setFixedWidth(22)
            name = QLabel(f"{row + 1}. {title}")
            detail = QLabel(what)
            detail.setWordWrap(True)
            detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            detail.setOpenExternalLinks(True)
            holder = QWidget()                  # the step's pills, as wide as every step's (owner, 01-11-2026: the
            holder.setFixedWidth(PILLS_PX)      # pills took the width and the lines beside them were cut)
            box = QHBoxLayout(holder)
            box.setContentsMargins(0, 0, 0, 0)
            for widget in pills[key]:
                box.addWidget(widget, 1 if isinstance(widget, QLineEdit) else 0)
            steps.addWidget(mark, row, 0)
            steps.addWidget(name, row, 1)
            steps.addWidget(detail, row, 2)
            steps.addWidget(holder, row, 3)
            self.marks[key], self.titles[key], self.details[key] = mark, name, detail
        # What the release holds is a tab of its own, Contents (owner, 01-11-2026: with the steps on one tab the
        # table was squeezed); the steps have this tab, each with its pill.
        self.contents = QWidget()
        contents = QVBoxLayout(self.contents)
        contents.addLayout(info_row(
            "What the release holds: the versions offered follow the CHANGELOG entries; type another to override.",
            "One release of the suite: each app that ships something new since its last release, the portal, and "
            "core when it changed since its last version. The version offered first "
            "follows the CHANGELOG entries since the last tag (<b>Breaking.</b> major, <b>Added.</b> minor, "
            "<b>Fixed.</b> patch); type another to override it. The portal's version says <b>auto</b>: it "
            "is worked out when the release is written, at least what the app releases need, and can be typed "
            "too. Notes become the release notes on GitHub."))
        contents.addWidget(self.table, 1)
        lay = QVBoxLayout(self)
        lay.addLayout(info_row(
            "The release's steps in their order: the one to do now has its pill lit and an orange ▶.",
            "The release, step by step: Get up to date, Commit your changes, Push them, CI passes, Start new "
            "release (what it holds is on the Contents tab), the release on GitHub (Stop or Resume), Device "
            "test, Publish (or Not OK), Bring in the pin commit and All runs finished. Only the step to do now has "
            "its pill lit and an orange ▶; a step done has a green ✓, one that failed a red !, and the line beside "
            "each says what there is to do. Only the lit pill does anything, so you never need a command or another "
            "tab. Start new release starts by itself when CI passes while this window is open; the last step has "
            "its check when GitHub runs nothing more."))
        lay.addWidget(self.video_banner)
        lay.addWidget(self.slow_banner)
        lay.addWidget(self.times_row)
        lay.addWidget(self.why_not)
        # The steps scroll when the window is lower than they are (owner, 01-11-2026: on a small screen the lines
        # beside the pills were cut off), never sideways: the pills' width is fixed, the lines wrap.
        inside = QWidget()
        column = QVBoxLayout(inside)
        column.setContentsMargins(0, 0, 0, 0)
        column.addLayout(steps)
        column.addWidget(self.state)
        column.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidget(inside)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lay.addWidget(scroll, 1)

    # --- how long the release takes -------------------------------------------------------------------------------

    def check_times(self) -> None:
        """Reads the releases' times from GitHub off the GUI thread; the build indicator asks with each of its looks."""
        source, root = self.release_window.times_source, self.release_window.root
        if source is None or self.time_checker.running:
            return

        def read() -> object:
            try:
                return source(root)
            except (OSError, ValueError) as exc:      # offline, or GitHub's limit used up: the times stay as they are
                return exc
        self.time_checker.start(read)

    def deviation_limit(self) -> int:
        settings = self.release_window.settings
        try:
            return int(settings.value(flow.DEVIATION_KEY, flow.DEVIATION_LIMIT)) if settings is not None \
                else flow.DEVIATION_LIMIT
        except (TypeError, ValueError):
            return flow.DEVIATION_LIMIT

    def times_checked(self, result: object) -> None:
        if isinstance(result, list):
            self.times = result
        self.show_times()

    def kept_clock(self) -> flow.Clock:
        """The clock a window before this one left running, so a restart of the tool in the middle of a release keeps
        its time: what was worked until then, not the time the tool was closed. One that ended is over (owner,
        20-11-2026: "If I open NRT to start a new release ... everything before it is previous"), as is one that is
        too old to be a release still being made, and one kept in the form of before (start and end alone)."""
        settings = self.release_window.settings
        try:
            start, end, worked, _since = (float(x) for x in str(settings.value(CLOCK_KEY, "") or "").split()) \
                if settings is not None else flow.NO_CLOCK
        except ValueError:
            return flow.NO_CLOCK
        return (start, 0.0, worked, 0.0) if start and not end and time.time() - start < flow.CLOCK_STALE \
            else flow.NO_CLOCK

    def recorded(self) -> dict[str, float]:
        """The releases this tool timed, by release commit: the seconds their steps worked up to the device test."""
        settings = self.release_window.settings
        marks = str(settings.value(RECORDED_KEY, "") or "").split() if settings is not None else self.recorded_here
        found = {}
        for mark in marks:
            sha, _, seconds = mark.partition(":")
            try:
                found[sha] = float(seconds)
            except ValueError:
                continue
        return found

    def run_clock(self, step: str, running: bool, facts: flow.Facts) -> None:
        """The clock after a look at the steps (flow.clock_step), kept in the settings; a release whose run passed
        is written down with its time, for the Previous release box of the next one."""
        clock = flow.clock_step(self.clock, step, running, facts, time.time())
        if clock == self.clock:
            return
        self.clock = clock
        settings = self.release_window.settings
        if settings is not None:
            settings.setValue(CLOCK_KEY, " ".join(str(value) for value in clock))
        if clock[1] and facts.run is not None:
            self.clock_sha = facts.run.sha
            mark = f"{facts.run.sha}:{round(clock[2])}"
            if settings is not None:
                kept = str(settings.value(RECORDED_KEY, "") or "").split()
                settings.setValue(RECORDED_KEY, " ".join([*kept, mark][-20:]))
            else:
                self.recorded_here.append(mark)
        self.show_times()

    def show_times(self) -> None:
        """Previous release, Current release and the deviation (owner, 20-11-2026). Previous: the last release that
        went out before the one being made, with the time this tool measured for it, or GitHub's own (its CI and its
        release run) for a release it did not time. Current: the release being made, from the first step pressed to
        the device test, counting while it is made; a dash while none is. The banner when the current one takes more
        than the limit longer; while it is made a deviation says nothing yet unless it is over the limit already."""
        times, limit = self.times, self.deviation_limit()
        start, end = self.clock[:2]
        self.times_row.setVisible(bool(times) or bool(start))
        self.slow_banner.hide()
        if bool(start and not end) != self.ticking.isActive():
            self.ticking.start() if start and not end else self.ticking.stop()
        # The previous one: out, and not the one the clock times (its commit is younger than the clock's start)
        before = next((t for t in times if not t.running and t.sha != self.clock_sha
                       and (not start or t.at < start)), None)
        previous = None
        if before is None:
            self.time_before.set_value("—", "No release before this one on GitHub.")
        else:
            measured = self.recorded().get(before.sha)
            previous = measured if measured is not None else before.total
            self.time_before.set_value(
                flow.duration_text(previous), f"Release commit {before.sha[:7]}. " + (
                    "Measured here: the time its steps worked, up to the device test."
                    if measured is not None else
                    f"Not timed by this tool, so GitHub's own time: its CI before Start "
                    f"{flow.duration_text(before.before) if before.before else 'not known'}, and from Start to the "
                    f"end of the release on GitHub {flow.duration_text(before.release)}. Nothing of this computer "
                    "(the push with CI's jobs here, waiting) is in it."))
        current, counting = None, False
        if start:
            current, counting = flow.clock_time(self.clock, time.time()), not end
            self.time_now.set_value(flow.duration_text(current) + (" so far" if counting else ""),
                                    "The time the steps of this release worked, added up, from the first step "
                                    "pressed to the device test: the commands on this computer, GitHub's CI and "
                                    "the release run. The time the tool waited for you is not counted.")
        elif times and times[0].running:        # started elsewhere, or before this window: GitHub's time so far
            current, counting = times[0].total, True
            self.time_now.set_value(flow.duration_text(current) + " so far",
                                    f"Release commit {times[0].sha[:7]}, not started from this window: GitHub's own "
                                    "time, its CI before Start and its release run so far.")
        else:
            self.time_now.set_value("—", "No release is being made. The time starts with the first step you press "
                                         "(Get up to date, Commit, Push or Start new release).")
        more = flow.deviation(current, previous)
        over = more is not None and round(more) > limit
        known = more is not None and (over or not counting)
        self.time_deviation.set_value(flow.deviation_text(more) if known else "—",
                                      f"The current release against the previous one. Over "
                                      f"{flow.duration_text(limit)} longer shows an orange banner.")
        self.time_deviation.set_colour(ORANGE if over else GREY)
        if over:
            self.slow_note.setText(
                f"This release {'is taking' if counting else 'took'} {flow.duration_text(more)} longer than the "
                f"previous one up to the device test ({flow.duration_text(current)} against "
                f"{flow.duration_text(previous)}).")
            self.slow_banner.show()

    # --- what the release holds -----------------------------------------------------------------------------------

    def fill(self) -> None:
        """The rows of the release as the checkout is now; what was typed in a row that is still there stays."""
        # What the owner typed stays; a version only offered does not (owner, 31-10-2026: after the tags were
        # fetched, the old offer 5.3.0 stayed in the table as if typed, and Start refused it)
        typed = {pick.label: (combo.currentText() if combo.currentText() != pick.choices[0] else "", notes.text())
                 for pick, combo, notes in self.rows}
        root = self.release_window.root
        self.picks = flow.picks(root) if flow.releases_on_github(root) else []
        self.table.setRowCount(len(self.picks))
        self.rows = []
        for i, pick in enumerate(self.picks):
            for col, text in ((0, pick.label), (1, pick.unit.version), (3, pick.why)):
                item = QTableWidgetItem(text)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setToolTip(pick.why)
                if col == 0 and pick.unit.kind == "app":
                    item.setForeground(QColor(ORANGE))
                self.table.setItem(i, col, item)
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItems(pick.choices)
            combo.setToolTip(f"{pick.choices[0]}: {pick.why}.\n\n{SEMVER_TIP}")
            notes = QLineEdit()
            notes.setPlaceholderText("What this release brings (optional)")
            if pick.label in typed:
                if typed[pick.label][0]:
                    combo.setEditText(typed[pick.label][0])
                notes.setText(typed[pick.label][1])
            self.table.setCellWidget(i, 2, combo)
            self.table.setCellWidget(i, 4, notes)
            self.rows.append((pick, combo, notes))
        self.portal_choice.clear()
        self.portal_choice.addItems(flow.waiting_portals(root))
        self.show_video(flow.video_reason(root))

    def chosen(self) -> list[flow.Pick]:
        for pick, combo, notes in self.rows:
            pick.version, pick.notes = combo.currentText().strip(), notes.text()
        return [pick for pick, _combo, _notes in self.rows]

    # --- the steps ------------------------------------------------------------------------------------------------

    def read_facts(self) -> flow.Facts:
        """What the steps stand on, from git and the runs the header fetched (it costs no request)."""
        window = self.release_window
        root, base = window.root, window.base()
        runs = window.build.runs
        head = self.head = (rp.git(root, "rev-parse", "HEAD") or "").strip()
        run = flow.cycle_run(root, runs, self.rejected(flow.release_run(runs)))
        unstaged, staged, ahead = rp.git_state(root, base)
        return flow.Facts(
            behind=rp.behind(root, base) or int(flow.pushed_elsewhere(root, runs) is not None), dirty=unstaged or staged, ahead=ahead,
            ci=flow.ci_state(runs, head) if window.build.source is not None else "unknown",
            unpushed=flow.unpushed_release(root, base), something=bool(self.picks), run=run,
            drafts=[t for t in flow.waiting_portals(root, run.sha) if not flow.published(root, runs, t)]
            if run else [],
            restart=run is not None and run.sha != head, rejected=self.rejected(run),
            push_failed=self.push_failed[1] if ahead and self.push_failed[0] == head else "",
            building=flow.still_running(runs))

    def pushing(self) -> bool:
        """Whether the command that runs is the Push step's."""
        return self.release_window.commands.running == rp.push_command()

    def command_output(self, _data: str) -> None:
        """A piece of the running command's output: while Push runs, its step and the header's ticker say how far
        CI's jobs here are."""
        if not self.pushing():
            return
        progress = flow.local_ci(self.release_window.commands.output_of_run)
        if progress.started:
            self.release_window.ticker.show_local(progress.line(), failed=bool(progress.failed))
            self.show_state()

    def command_ended(self) -> None:
        """A command ended: when it was the recording of the portal video, whether the video is current now; when it
        was Push, how (push_failure), kept for this HEAD until it is pushed or changes; the ticker goes back to
        GitHub's runs."""
        commands = self.release_window.commands
        if commands.last_command == flow.RECORD_VIDEO:      # the video may be current now, the status unchanged
            self.show_video(flow.video_reason(self.release_window.root))
            return
        if commands.last_command != rp.push_command():
            return
        head = (rp.git(self.release_window.root, "rev-parse", "HEAD") or "").strip()
        why = flow.push_failure(commands.output_of_run, commands.last_code)
        self.push_failed = (head, why) if why else ("", "")
        self.release_window.ticker.show_local("")

    def rejected(self, run: rp.BuildRun | None) -> list[str]:
        """The drafts of *run* the owner said Not OK to, kept in NRT's settings by the run (a run made again makes its
        draft anew, untested); without settings, for this session."""
        if run is None:
            return []
        settings = self.release_window.settings
        if settings is None:
            return list(self.rejected_here.get(run.url, []))
        marks = str(settings.value(REJECTED_KEY, "") or "").split()
        return [mark.split("|", 1)[1] for mark in marks if mark.startswith(f"{run.url}|")]

    def show_state(self) -> None:
        """Each step's mark and line, and only the pills of the step to do now lit (none while a command runs)."""
        window = self.release_window
        idle = not window.commands.is_running() and bool(window.commands.bash)
        facts = self.facts = self.read_facts()
        self.choose_drafts(facts.drafts)              # before the lines, which name where the chosen one is tested
        states = flow.step_states(facts)
        now = flow.current_step(facts)
        running = window.commands.is_running()
        if running and now:
            states[now] = "running"
        self.run_clock(now, running, facts)
        for key, _title, what in flow.STEPS:
            sign, color = MARKS[states[key]]
            self.marks[key].setText(sign)
            self.marks[key].setStyleSheet(f"color:{color}; font-weight:800;")
            lit = states[key] in ("now", "failed", "running")
            self.titles[key].setStyleSheet(f"font-weight:800; color:{color};" if lit else
                                           "font-weight:600;" if states[key] == "done" else f"color:{GREY};")
            self.details[key].setText(self.detail(key, states[key], facts) or what)
        reasons = flow.ready(window.root, window.base()) if self.picks and not facts.unpushed else []
        self.why_not.setText("Nothing to release: no app changed since its last release." if not self.picks and not now
                             else "")
        self.why_not.setVisible(bool(self.why_not.text()))
        self.pull_button.setEnabled(idle and now == "pull")
        self.commit_button.setEnabled(idle and now == "commit" and bool(self.commit_message.text().strip()))
        self.commit_message.setEnabled(now == "commit")
        self.push_button.setEnabled(idle and now == "push")
        self.rerun_ci_button.setEnabled(idle and now == "ci" and facts.ci == "failed" and bool(self.rerunnable()))
        self.start_button.setText("Push and start" if facts.unpushed else "Start new release")
        self.start_button.setEnabled(idle and now == "start" and not self.video_reason
                                     and (bool(facts.unpushed) or not reasons))
        self.record_button.setEnabled(idle)
        run = facts.run
        self.stop_button.setEnabled(idle and now == "run" and run is not None and not run.done)
        self.resume_button.setEnabled(idle and now == "run" and run is not None and run.done and not run.passed)
        self.resume_button.setText("Start again on this commit" if facts.restart else "Resume run")
        self.portal_choice.setVisible(self.portal_choice.count() > 1)
        self.test_button.setEnabled(idle and now == "test" and bool(facts.drafts))
        self.test_button.setToolTip("Install the draft portal on this device and start it")
        self.publish_button.setEnabled(idle and now == "test")
        self.reject_button.setEnabled(now == "test")
        self.finish_button.setEnabled(idle and now == "finish")
        last = flow.release_run(window.build.runs)
        self.state.setText(f'Last {flow.WORKFLOW_NAME}: {last.outcome} on {last.sha[:7]}. <a href="{last.url}">Open '
                           "the run</a>" if last is not None else "")
        self.state.setStyleSheet(f"color:{GREY};")
        # CI passed on the commit this window waited for: Start new release follows by itself (owner, 20-11-2026),
        # once nothing holds it (a command that runs, the portal video, a tree not ready). After the steps are
        # drawn, never from inside them.
        if now == "ci":
            self.ci_waited = self.head
        elif now != "start" or self.ci_waited != self.head:
            self.ci_waited = ""
        elif idle and self.autostart_on() and not self.video_reason and not reasons \
                and flow.autostart(facts, self.ci_waited, self.head):
            self.ci_waited = ""
            QTimer.singleShot(0, self.auto_start)

    def autostart_on(self) -> bool:
        """Start new release follows CI by itself unless NRT's settings say release/autostart=false."""
        settings = self.release_window.settings
        kept = str(settings.value(flow.AUTOSTART_KEY, "true")) if settings is not None else "true"
        return kept.strip().lower() not in ("false", "0", "no", "off")

    def auto_start(self) -> None:
        """Start new release without its pill and its question, when it is still the step to do."""
        window = self.release_window
        if window.commands.is_running() or flow.current_step(self.read_facts()) != "start":
            return
        self.start(asked=False)

    def detail(self, key: str, state: str, facts: flow.Facts) -> str:
        """The step's line while it is the one to do or failed: what is there to do, in words; "" for its usual
        line."""
        if state == "running":
            if key == "push":                   # CI's jobs here, as they end (owner, 15-11-2026: it seemed to hang)
                progress = flow.local_ci(self.release_window.commands.output_of_run)
                if progress.started:
                    return progress.line() + " Then git push; the output is on the Commands tab."
            return RUNNING.get(key, RUNNING_ELSE)
        if key == "push" and state == "failed" and facts.push_failed:
            return facts.push_failed
        if key == "test" and state == "later" and facts.drafts and flow.current_step(facts) in (
                "pull", "commit", "push", "ci", "start"):
            # After Not OK, or after a restart of NRT, which keeps nothing of its own: the draft says it is still there
            return (f"{', '.join(facts.drafts)} is still a draft, not published: Start new release replaces it with "
                    "a new one.")
        if key == "finish" and state == "done" and facts.run is not None:
            return flow.READY                   # a release is out, GitHub runs nothing more and it is pulled in
        if state not in ("now", "failed"):
            return ""
        window = self.release_window
        if key == "ready":
            return (f"GitHub still runs {', '.join(facts.building)}: wait until "
                    f"{'it' if len(facts.building) == 1 else 'they'} finished. Nothing to press"
                    + (": git pull comes after it." if facts.behind else "."))
        if key == "pull":
            return f"{facts.behind} commit{'s' if facts.behind != 1 else ''} on GitHub that this checkout lacks."
        if key == "commit":
            files = len(flow.dirty_paths(window.root))
            return f"{files} file{'s' if files != 1 else ''} changed. Keep the message or type your own, then Commit."
        if key == "push":
            return f"{facts.ahead} commit{'s' if facts.ahead != 1 else ''} to push."
        if key == "ci":
            if facts.ci == "failed" and not self.rerunnable():
                return ("Run CI again asked GitHub to start the failed jobs again: wait until GitHub shows them "
                        "running. When a test failed, running it again does not help: fix it, then Commit and Push.")
            if facts.ci == "failed":
                return ("CI failed on this commit. When it was GitHub's own trouble (an error of its servers, a job "
                        "that never started): Run CI again. When a test failed: fix it, then Commit and Push.")
            then = " Start new release follows by itself." if facts.something and self.autostart_on() else ""
            return (f"CI is running on this commit: wait until it passed.{then}" if facts.ci == "building" else
                    f"GitHub has no CI run on this commit yet: wait a moment.{then}")
        if key == "start":
            if self.video_reason:
                return "Record a new portal video first (the orange banner): the release waits for it."
            return (f"The release commit is not pushed yet ({facts.unpushed}): Push and start." if facts.unpushed
                    else "Check the versions on the Contents tab, then Start new release.")
        if key == "run" and facts.run is not None:
            link = f' <a href="{facts.run.url}">Open the run</a>'
            if not facts.run.done:
                return (f"{flow.WORKFLOW_NAME} is {facts.run.outcome} on {facts.run.sha[:7]}. Its first job waits until "
                        f"CI passed on that commit, then it builds; Device test and Publish come after it. Wait, or "
                        f"Stop run.{link}")
            if facts.restart:
                return (f"{flow.WORKFLOW_NAME} ended {facts.run.outcome} on {facts.run.sha[:7]}; the fix is pushed and "
                        f"passed CI: Start again on this commit (the release is not written anew).{link}")
            return (f"{flow.WORKFLOW_NAME} ended {facts.run.outcome}: when it failed on something of GitHub's, Resume "
                    f"run; when the code must change, fix it, then Commit, Push, and start it again here.{link}")
        if key == "test" and state == "failed":
            return (f"Not OK: {', '.join(facts.drafts)} stays a draft, no portal sees it. Fix what the test showed, "
                    "then Commit your changes, Push them and, once CI passes, Start new release: the portal is built "
                    "anew, the apps already out are skipped. Device test tests this draft again; Publish still "
                    "publishes it.")
        if key == "test" and facts.drafts:
            return f"{', '.join(facts.drafts)} is a draft: Device test, then Publish when it works or Not OK."
        if key == "publish" and facts.drafts:
            return "After the device test: Publish, or Not OK."
        if key == "finish":
            return "The release is out and GitHub runs nothing more: git pull brings in its Pin ... commit."
        return ""

    def choose_drafts(self, drafts: list[str]) -> None:
        """Only the portals still drafts in the choice, the chosen one kept while it is one (owner, 05-11-2026: after
        the board's Publish it stayed on portal-v15.2.0, so Publish published it again and the other draft stayed)."""
        if not drafts:
            return
        items = [self.portal_choice.itemText(i) for i in range(self.portal_choice.count())]
        if items == drafts:
            return
        chosen = self.portal_choice.currentText()
        self.portal_choice.blockSignals(True)          # its change re-reads the steps: not while it is filled here
        self.portal_choice.clear()
        self.portal_choice.addItems(drafts)
        if chosen in drafts:
            self.portal_choice.setCurrentText(chosen)
        self.portal_choice.blockSignals(False)

    # --- the pills ------------------------------------------------------------------------------------------------

    def rerun_ci(self) -> None:
        window = self.release_window
        head = (rp.git(window.root, "rev-parse", "HEAD") or "").strip()
        failed = flow.not_asked(flow.failed_ci(window.build.runs, head), window.rerun_asked)
        if failed:
            window.rerun_asked.update((r.url, r.attempt) for r in failed)
            window.run_git(flow.rerun_ci_command(failed))

    def rerunnable(self) -> list[rp.BuildRun]:
        """The failed CI runs of HEAD that Run CI again has not asked for yet."""
        window = self.release_window
        head = (rp.git(window.root, "rev-parse", "HEAD") or "").strip()
        return flow.not_asked(flow.failed_ci(window.build.runs, head), window.rerun_asked)

    def pull(self) -> None:
        self.release_window.run_git(rp.pull_command())

    def commit(self) -> None:
        message = self.commit_message.text().strip()
        if not message:
            return
        window = self.release_window
        try:
            if not self.offer_portal_bumps():
                return
            window.run_git(flow.commit_work_command(window.root, message, window.base(), shlex.quote(sys.executable)))
        except Exception as exc:                # NRT keeps running: the Commands tab says the commit failed
            self.output.set_text(f"Commit failed: {exc}")
            return
        self.commit_message.setText(DEFAULT_MESSAGE)

    def offer_portal_bumps(self) -> bool:
        """An apps.toml that changed since the last portal release needs a portal bump, or the commit's
        manifest check refuses the commit (owner, 02-11-2026: the step only refused): the bump is offered here
        (plan.portal_offer), and written with its CHANGELOG entry on a yes. False when a no leaves the commit
        where it is."""
        window = self.release_window
        root, base = window.root, window.base()
        offer = rp.portal_offer(root, base)
        if offer is not None:
            version, reason, why = offer
            name = rp.suite_name(root)
            answer = QMessageBox.question(
                self, "Commit", f"{name}: apps.toml changed since its last portal release ({why}), so the commit's "
                f"manifest check refuses the commit until the portal is bumped.\n\nBump the portal to {version} "
                f"({reason}) and write its CHANGELOG entry, then commit?")
            if answer != QMessageBox.StandardButton.Yes:
                self.output.set_text(f"Not committed: {name}'s portal needs a bump first (apps.toml changed: {why}). "
                                     "Say yes here to write it.")
                return False
            changed, text = rp.write_portal_bump(root, base, version)
            self.output.set_text(f"{name}: portal {version} in " + ", ".join(p.relative_to(root).as_posix()
                                 for p in changed) + f" and CHANGELOG entry \"{text}\" ({reason}): apps.toml changed "
                                 f"({why}), so the commit's manifest check needs this bump. The portal release itself "
                                 "follows in the release.")
            window.reload()
        return True

    def show_video(self, reason: str) -> None:
        """The portal video's banner: shown with *reason* while the video must be recorded first."""
        self.video_reason = reason
        self.video_note.setText(reason)
        self.video_banner.setVisible(bool(reason))
        self.show_state()

    def record_video(self) -> None:
        """Records the wiki's Portal Tour on the Commands tab; when it ends, the checkout is read again and the
        banner goes."""
        self.release_window.run_git(flow.RECORD_VIDEO)

    def start(self, asked: bool = True) -> None:
        """Start new release. *asked* False: started by itself after CI passed (auto_start), so without the
        question; what holds a release still shows in its message."""
        window = self.release_window
        self.show_video(flow.video_reason(window.root))        # again, right before: the banner may be minutes old
        if self.video_reason:
            QMessageBox.warning(self, "Start new release", self.video_reason)
            return
        pending = flow.unpushed_release(window.root, window.base())
        if pending:                             # the release commit is made; its push stopped: push and start
            command = flow.push_and_start_command()
            if window.confirm_git("Push and start", f"Push the release commit and start it on GitHub:\n\n{pending}",
                                  command):
                window.run_git(command)
            return
        # The last releases are read from the tags here: GitHub's first, so a portal published since counts; what
        # main has that this checkout lacks (the last release's Pin ... commit) comes in first, then the versions
        # are read again and shown in the question below (owner, 31-10-2026: no second Start, nothing by hand)
        fetched = flow.fetch_tags(window.root)
        if isinstance(fetched, flow.FetchFailed):
            QMessageBox.warning(self, "Start new release", fetched.explain())
            return
        pulled = flow.catch_up(window.root, window.base())
        if pulled is None:
            QMessageBox.warning(self, "Start new release", f"{window.base()} has commits this checkout lacks, and "
                                "git pull --rebase could not bring them in: Get up to date first.")
            return
        if fetched or pulled:
            window.reload()
        reasons = flow.ready(window.root, window.base())
        chosen = self.chosen()
        problems = flow.problems(chosen)
        if reasons or problems or not chosen:
            QMessageBox.warning(self, "Start new release", "\n".join(reasons + problems) or "Nothing to release.")
            return
        rows = "\n".join(f"{p.label}: {p.unit.version} -> {p.version or p.choices[0]}" for p in chosen)
        if asked and not window.confirm_git("Start new release", "Write this release, commit it, push it to main "
                                            f"and start it on GitHub:\n\n{rows}",
                                            flow.start_command("Release ...")):
            return
        log, tags = flow.write(window.root, chosen, window.base())
        message = flow.commit_message(tags)
        log = ([] if asked else ["CI passed: the release starts by itself.", rows, ""]) + log
        log += ["", f"Commit \"{message}\", push, and {flow.RELEASE_WORKFLOW} on GitHub: see Commands."]
        self.output.set_text("\n".join(log))
        window.run_git(flow.start_command(message))

    def run(self) -> rp.BuildRun | None:
        return flow.release_run(self.release_window.build.runs)

    def stop_run(self) -> None:
        run = self.run()
        if run is not None and QMessageBox.question(
                self, "Stop run", f"Stop {flow.WORKFLOW_NAME} on {run.sha[:7]}? What is published stays; no "
                                  "portal is published by it.") == QMessageBox.StandardButton.Yes:
            self.release_window.run_git(flow.stop_command(run))

    def resume_run(self) -> None:
        """Resume run: the failed jobs again on the same commit; with a fix on top (restart), the release started
        again on HEAD, written as it is."""
        run = self.run()
        if run is None:
            return
        if self.facts.restart:
            window = self.release_window
            if window.confirm_git("Start again on this commit", f"Start {flow.WORKFLOW_NAME} again on HEAD, the fix on "
                                  f"top of {run.sha[:7]}: the release as it is written, nothing new is written.",
                                  flow.restart_command()):
                window.run_git(flow.restart_command())
            return
        self.release_window.run_git(flow.resume_command(run))

    def device_test(self) -> None:
        tag = self.portal_choice.currentText()
        if not tag:
            return
        try:
            self.release_window.launch(flow.device_test_line(self.release_window.root, tag))
        except RuntimeError as exc:
            self.output.set_text(str(exc))
            return
        self.output.set_text(f"A terminal downloads the draft of {tag}, checks it against its SHA256SUMS, installs "
                             "it and starts it. Test it as a user would; then Publish, or Not OK.")

    def publish(self) -> None:
        tag = self.portal_choice.currentText()
        if tag and self.release_window.confirm_git(
                "Publish", f"The device test of {tag} passed: publish it. Its tag is made, the portals offer it from "
                           "now on and it is GitHub's Latest release.", flow.publish_command(tag)):
            self.release_window.run_git(flow.publish_command(tag))

    def reject(self) -> None:
        """Not OK: the draft stays unpublished, and the Device test step says so in red until the fix is committed
        (owner, 30-10-2026: it only wrote a line below, which looked like nothing)."""
        tag = self.portal_choice.currentText()
        run = self.run()
        if tag and run is not None:
            settings = self.release_window.settings
            if settings is not None:
                kept = str(settings.value(REJECTED_KEY, "") or "").split()
                settings.setValue(REJECTED_KEY, " ".join([*kept, f"{run.url}|{tag}"][-20:]))
            else:
                self.rejected_here.setdefault(run.url, []).append(tag)
        self.output.set_text(f"{tag} stays a draft: no portal sees it. Fix what the device test showed, then do the "
                             "steps again from Commit your changes: the apps already out are skipped and the portal "
                             "is built anew.")
        self.release_window.tabs.setCurrentWidget(self)
        self.show_state()
