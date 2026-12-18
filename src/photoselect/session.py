import os
import shutil
import stat
from pathlib import Path
from threading import Lock

from .scanner import checked_stat, scan


def fingerprint(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def identical(source, target):
    with source.open("rb") as a, target.open("rb") as b:
        while chunk := a.read(256 * 1024):
            if chunk != b.read(len(chunk)):
                return False
        return not b.read(1)


def copy_original(source, target):
    before = checked_stat(source)
    target.parent.mkdir(exist_ok=True)
    checked_stat(target.parent, directory=True)
    try:
        output = target.open("xb")
    except FileExistsError:
        if checked_stat(target).st_size == before.st_size and identical(source, target):
            return None  # Already selected in an earlier session.
        raise OSError(f"A different file named {target.name} already exists.") from None

    # copy2 would reopen the destination for overwrite. Keep exclusive creation
    # and copy its metadata separately instead.
    with output:
        created = os.fstat(output.fileno())
        try:
            with source.open("rb") as original:
                if not os.path.samestat(before, os.fstat(original.fileno())):
                    raise OSError("Source changed during selection.")
                shutil.copyfileobj(original, output, 256 * 1024)
                if fingerprint(before) != fingerprint(os.fstat(original.fileno())):
                    raise OSError("Source changed during selection.")
            output.flush()
        except BaseException:
            output.close()
            if os.path.samestat(created, checked_stat(target)):
                target.unlink()
            raise
    if not os.path.samestat(created, checked_stat(target)):
        raise OSError("Destination changed during selection.")
    try:
        shutil.copystat(source, target, follow_symlinks=False)
        if os.name == "nt" and not before.st_mode & stat.S_IWRITE:
            target.chmod(stat.S_IWRITE)  # Windows cannot unlink read-only copies.
    except OSError:
        pass  # Filesystems differ in metadata support.
    copied = checked_stat(target)
    if not os.path.samestat(created, copied):
        raise OSError("Destination changed during selection.")
    return fingerprint(copied)


class Session:
    def __init__(self, directory):
        self.root = Path(directory).expanduser().resolve(strict=True)
        self.root_info = checked_stat(self.root, directory=True)
        self.destination = self.root / "selected_photos"
        self.names = scan(self.root)
        self.history = []
        self.selected = 0
        self.revision = 0
        self.lock = Lock()

    @property
    def current(self):
        if len(self.history) < len(self.names):
            return self.root / self.names[len(self.history)]

    def check_root(self):
        if not os.path.samestat(self.root_info, checked_stat(self.root, directory=True)):
            raise OSError("Source directory changed. Restart PhotoSelect.")

    def state(self):
        path = self.current
        size = None
        if path:
            try:
                self.check_root()
                size = checked_stat(path).st_size
            except OSError:
                pass
        return dict(revision=self.revision, total=len(self.names), reviewed=len(self.history),
                    selected=self.selected, skipped=len(self.history) - self.selected,
                    name=path.name if path else None, size=size, destination=str(self.destination))

    def act(self, action):
        if action == "undo" and self.history:
            selected, created = self.history[-1]
            if created:
                self.check_root()
                checked_stat(self.destination, directory=True)
                target = self.destination / self.names[len(self.history) - 1]
                if fingerprint(checked_stat(target)) != created:
                    raise OSError("The selected copy changed. Undo stopped to protect it.")
                target.unlink()
            self.history.pop()
            self.selected -= selected
        elif action in ("select", "skip") and self.current:
            selected = action == "select"
            created = None
            if selected:
                self.check_root()
                created = copy_original(self.current, self.destination / self.current.name)
            self.history.append((selected, created))
            self.selected += selected
        else:
            raise ValueError("Action unavailable.")
        self.revision += 1
