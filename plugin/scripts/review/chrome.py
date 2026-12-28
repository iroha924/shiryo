"""Drive an installed Chrome or Edge over its debugging pipe, with the standard library only."""
import json
import os
import queue
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

FLAGS = ("--headless=new", "--remote-debugging-pipe", "--no-first-run", "--no-default-browser-check",
         "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync",
         "--use-mock-keychain", "--password-store=basic", "--host-resolver-rules=MAP * ~NOTFOUND")


class Unavailable(Exception):
    """The browser could not be used. This says nothing about the report."""


def candidates():
    if sys.platform == "darwin":
        for name in ("Google Chrome", "Microsoft Edge", "Chromium"):
            for folder in (Path("/Applications"), Path.home() / "Applications"):
                yield folder / f"{name}.app/Contents/MacOS/{name}"
    elif os.name == "nt":
        for name in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
            for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
                if os.environ.get(key):
                    yield Path(os.environ[key]) / name
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
            found = shutil.which(name)
            if found:
                yield Path(found)


def installed():
    return next((path for path in candidates() if path.is_file()), None)


class Posix:
    """Chrome reads commands from descriptor 3 and writes replies to descriptor 4."""
    def __init__(self, command, read, write):
        import fcntl
        # Move both ends out of the way so that neither is overwritten while 3 and 4 are assigned.
        moved = [fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 10) for fd in (read, write)]
        try:
            actions = [(os.POSIX_SPAWN_OPEN, fd, os.devnull, os.O_RDWR, 0) for fd in range(3)]
            actions += [(os.POSIX_SPAWN_DUP2, moved[0], 3), (os.POSIX_SPAWN_DUP2, moved[1], 4)]
            self.pid = os.posix_spawn(command[0], command, os.environ, file_actions=actions)
        finally:
            for fd in moved:
                os.close(fd)

    def stop(self, seconds):
        for sent in (None, signal.SIGTERM, signal.SIGKILL):
            if sent:
                os.kill(self.pid, sent)
            limit = time.monotonic() + seconds
            while time.monotonic() < limit:
                if os.waitpid(self.pid, os.WNOHANG)[0]:
                    return
                time.sleep(.05)


class Windows:
    """Chrome receives the two inherited handles by number."""
    def __init__(self, command, read, write):
        import msvcrt
        handles = [msvcrt.get_osfhandle(fd) for fd in (read, write)]
        for handle in handles:
            os.set_handle_inheritable(handle, True)
        info = subprocess.STARTUPINFO(lpAttributeList={"handle_list": handles})
        self.process = subprocess.Popen([*command, "--remote-debugging-io-pipes=" + ",".join(map(str, handles))],
                                        startupinfo=info, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)

    def stop(self, seconds):
        for act in (None, self.process.terminate, self.process.kill):
            if act:
                act()
            try:
                self.process.wait(seconds)
                return
            except subprocess.TimeoutExpired:
                continue


class Chrome:
    """Use as a context manager. Only the browser started here is closed, with its temporary profile."""
    def __init__(self, path, seconds):
        self.path = path
        self.limit = time.monotonic() + seconds
        self.replies = queue.Queue()
        self.number = 0
        self.process = self.commands = None

    def __enter__(self):
        self.home = tempfile.mkdtemp(prefix="shiryo-browser-")
        pipes = []
        try:
            pipes += os.pipe()
            pipes += os.pipe()
            read, send, receive, write = pipes
            command = [str(self.path), *FLAGS, "--user-data-dir=" + self.home, "about:blank"]
            self.process = (Windows if os.name == "nt" else Posix)(command, read, write)
            for fd in (read, write):
                os.close(fd)
                pipes.remove(fd)
            self.commands = os.fdopen(send, "wb", buffering=0)
            pipes.remove(send)
            threading.Thread(target=self.listen, args=(receive,), daemon=True).start()
            pipes.remove(receive)
            self.version = self.call("Browser.getVersion", wait=20)["product"]
        except BaseException as error:
            for fd in pipes:
                os.close(fd)
            self.close()
            if isinstance(error, OSError):
                raise Unavailable(f"{self.path.name} did not start: {error}") from error
            raise
        return self

    def __exit__(self, *_):
        self.close()

    def listen(self, fd):
        with os.fdopen(fd, "rb", buffering=0) as stream:
            waiting = b""
            while True:
                try:
                    data = stream.read(1 << 16)
                except OSError:
                    data = b""
                if not data:
                    break
                *done, waiting = (waiting + data).split(b"\0") if b"\0" in data else (waiting + data,)
                for message in done:
                    self.replies.put(json.loads(message))
        self.replies.put(None)

    def call(self, method, session=None, wait=None, **params):
        self.number += 1
        message = dict(id=self.number, method=method, params=params)
        if session:
            message["sessionId"] = session
        try:
            data = json.dumps(message).encode() + b"\0"
            while data:
                data = data[self.commands.write(data):]
        except OSError as error:
            raise Unavailable(f"{self.path.name} closed the connection") from error
        limit = min(self.limit, time.monotonic() + wait) if wait else self.limit
        while True:
            try:
                reply = self.replies.get(timeout=max(0, limit - time.monotonic()))
            except queue.Empty:
                raise Unavailable(f"{self.path.name} did not answer {method} in time") from None
            if reply is None:
                raise Unavailable(f"{self.path.name} closed the connection")
            if reply.get("id") == self.number:
                if "error" in reply:
                    raise Unavailable(f"{method}: {reply['error'].get('message')}")
                return reply["result"]

    def open(self, url):
        target = self.call("Target.createTarget", url=url)["targetId"]
        return Page(self, target, self.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"])

    def close(self):
        if self.process:
            try:
                self.call("Browser.close", wait=5)
            except Unavailable:
                pass
            self.process.stop(5)
        if self.commands:
            self.commands.close()
        for _ in range(20):
            # Windows can hold profile files for a moment after the browser exits.
            shutil.rmtree(self.home, ignore_errors=True)
            if not os.path.exists(self.home):
                break
            time.sleep(.1)


class Page:
    def __init__(self, chrome, target, session):
        self.chrome, self.target, self.session = chrome, target, session

    def call(self, method, **params):
        return self.chrome.call(method, self.session, **params)

    def value(self, expression):
        reply = self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in reply:
            raise ValueError("the page raised an error: " + reply["exceptionDetails"].get("text", ""))
        return reply["result"].get("value")

    def until(self, expression):
        while True:
            value = self.value(expression)
            if value:
                return value
            time.sleep(.1)
            if time.monotonic() > self.chrome.limit:
                raise Unavailable("the screen check did not finish in time")

    def close(self):
        self.chrome.call("Target.closeTarget", targetId=self.target)
