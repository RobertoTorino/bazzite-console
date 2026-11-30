# SPDX-License-Identifier: GPL-3.0-or-later
from vram_manager import kargs, privileged
from conftest import CMDLINE, FakeLoader


def test_pages_in():
    assert kargs.pages_in("rw ttm.pages_limit=3014656 zswap.enabled=0") == 3014656
    assert kargs.pages_in("ttm.pages_limit=1 ttm.pages_limit=2") == 2         # the last one counts
    assert kargs.pages_in("rw ttm.pages_limit=many") is None
    assert kargs.pages_in("rw ttm.page_pool_size=3014656") is None and kargs.pages_in(None) is None
    assert kargs.mib(3014656) == 11776 and kargs.mib(None) is None
    assert [pages for _, pages in kargs.PRESETS] == [None, 3014656, 4194304]


def test_read_next_boot(tmp_path):
    boot = FakeLoader().bind(tmp_path / "boot/efi")
    assert kargs.read_next_boot(boot) == kargs.NextBoot(3014656)
    (boot / "cmdline.txt").write_text("root=LABEL=x rw quiet\n")
    assert kargs.read_next_boot(boot) == kargs.NextBoot(None)
    (boot / "cmdline.txt").write_text("rw quiet\n")
    assert kargs.read_next_boot(boot).error == "cmdline.txt has no root=, so the app does not change it."
    assert kargs.read_next_boot(tmp_path / "none").error.endswith("Is the loader's partition mounted?")


def test_apply(tmp_path):
    fake = FakeLoader("root=LABEL=x rw quiet")
    boot = fake.bind(tmp_path / "boot/efi")
    assert kargs.apply(fake, boot, 3014656, None) == ""
    assert fake.arguments == "root=LABEL=x rw quiet ttm.pages_limit=3014656"
    assert kargs.apply(fake, boot, 3014656, 3014656) == "" and len(fake.calls) == 1   # nothing to do: no call
    assert kargs.apply(fake, boot, 4194304, 3014656) == "" and "ttm.pages_limit=4194304" in fake.arguments
    assert kargs.apply(fake, boot, None, 4194304) == "" and fake.arguments == "root=LABEL=x rw quiet"
    assert fake.calls == [["--kargs", "3014656"], ["--kargs", "4194304"], ["--kargs", "none"]]
    fake.error = privileged.parse(126, "").error
    assert kargs.apply(fake, boot, 3014656, None) == "Not authorized: the password dialog was canceled or refused."


def test_apply_checks_the_line_afterwards(tmp_path):
    """The helper's answer is not taken for done: the line is read again and must hold what was asked."""
    fake = FakeLoader()
    boot = fake.bind(tmp_path / "boot/efi")

    def says_done(args):
        fake.calls.append(args)
        return privileged.Result(True, {"ok": True}, "")
    assert kargs.apply(says_done, boot, None, 3014656) == ("The helper wrote cmdline.txt, but it still has "
                                                           "ttm.pages_limit=3014656.")
    assert fake.arguments == CMDLINE


def test_the_ps5_emulators_driver_options_go_in_and_out_in_one_call(tmp_path):
    assert kargs.driver_in("rw amdgpu.sched_policy=2 amdgpu.cwsr_enable=1 amdgpu.ppfeaturemask=1") == (
        "amdgpu.sched_policy=2", "amdgpu.cwsr_enable=1")
    assert kargs.has_driver(kargs.DRIVER) and not kargs.has_driver(("amdgpu.sched_policy=2",))
    fake = FakeLoader("root=LABEL=x ttm.pages_limit=3014656 amdgpu.cwsr_enable=1")
    boot = fake.bind(tmp_path / "boot/efi")
    assert kargs.apply(fake, boot, 3670016, 3014656, True, ("amdgpu.cwsr_enable=1",)) == ""
    assert fake.calls == [["--kargs", "3670016", "--driver", "on"]]                    # one call, one password
    after = kargs.read_next_boot(boot)
    assert after.pages == 3670016 and kargs.has_driver(after.driver) and "amdgpu.cwsr_enable=1" not in after.driver
    assert kargs.apply(fake, boot, 3014656, 3670016, False, after.driver) == ""
    assert kargs.read_next_boot(boot).driver == () and kargs.apply(fake, boot, 3014656, 3014656, False, ()) == ""
