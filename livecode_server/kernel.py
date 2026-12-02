"""livecode kernel to execute code in a sandbox.

Our copy (plan: CS/MAP.md, slice 2, plan session "Falcon: file names, limits, and who may call it"):
- Kernel.execute checks the request first (rules.check_exec_message), before it writes a file or starts a container.
- Each run happens in its own task (_run). That task always deletes the container and the run folder, also when the
  client leaves, because nothing in it waits for the client.
- The limits come from config.yml (key "limits"): output, time, runs at once, processes. See config.Limits.
"""
import asyncio
import contextlib
import json
import os
import shutil
import tempfile
from pathlib import Path

import aiodocker

from .msgtypes import ExecMessage
from .rules import check_exec_message
from . import config

# A missing "limits" key stops Falcon here, at start.
LIMITS = config.get_limits()

# At most max_parallel run containers at once; a later run waits here in line.
_RUN_SLOTS = asyncio.Semaphore(LIMITS.max_parallel)

# The running run tasks. asyncio keeps only weak references to tasks, so a run that nobody waits for any more
# (the client left) must be held here until it ends.
_RUNS = set()

# Marks the end of a run's messages in its queue.
_END = None


def _size(msg):
    """The size of a message as /exec sends it (one JSON line). This is what counts toward max_output_bytes."""
    return len(json.dumps(msg)) + 1


def _note(text):
    """A write message from Falcon itself (not from the program)."""
    return {"msgtype": "write", "file": "stdout", "data": f"\n[Falcon: {text}]\n"}


def _parse_line(line):
    """A log line of the container as a message. A line "--MSG-- <JSON object with msgtype>" is that message;
    an object with no msgtype gives None (skipped, as upstream). Any other line, also a bad --MSG-- line, is output."""
    if line.startswith("--MSG--"):
        try:
            msg = json.loads(line[len("--MSG--"):].strip())
        except ValueError:
            msg = None
        if isinstance(msg, dict):
            return msg if "msgtype" in msg else None
    return dict(msgtype="write", file="stdout", data=line)


class Kernel:
    def __init__(self, runtime):
        self.runtime = runtime

    async def execute(self, msg: ExecMessage):
        """Executes the code and yields the messages whenever something is printed by that code.

        Raises rules.RunRefused (on the first step) when the request breaks a rule; then nothing is written or started.
        """
        check_exec_message(msg)
        kspec = config.get_runtime(self.runtime)
        queue = asyncio.Queue()
        run = asyncio.create_task(self._run(kspec, msg, queue))
        _RUNS.add(run)
        run.add_done_callback(_RUNS.discard)
        try:
            while (kmsg := await queue.get()) is not _END:
                yield kmsg
            await run  # raises the run's error, if it had one
        finally:
            # No effect when the run has ended. Else the client left (or stopped reading): stop the run now.
            # The run's own clean-up deletes the container and the run folder.
            run.cancel()

    async def _run(self, kspec, msg, queue):
        """One run: write the files, wait for a free slot, run the container, put its messages in `queue`.
        Always ends with _END in the queue, the container deleted and the run folder removed."""
        root = tempfile.mkdtemp()
        try:
            if msg.code:
                self.save_file(root, msg.code_filename or kspec['code_filename'], msg.code)
            for f in msg.files:
                self.save_file(root, f['filename'], f['contents'])

            async with _RUN_SLOTS:
                container = await self.start_container(
                    image=kspec['image'], command=kspec['command'], root=root, env=msg.env)
                try:
                    await self._stream(container, queue)
                finally:
                    await self._remove(container)
                    await container.docker.close()
        finally:
            shutil.rmtree(root, ignore_errors=True)
            queue.put_nowait(_END)

    async def _stream(self, container, queue):
        """Put the container's messages in `queue`, within the limits, then its exit status.

        At a limit, Falcon kills the container and reads its log to the end without passing it on. The log is never
        closed early, so no connection to Docker is left open."""
        # Ask for the exit status now: AutoRemove deletes the container soon after it ends.
        exited = asyncio.create_task(container.wait())
        stopped = asyncio.Event()
        timer = asyncio.create_task(self._stop_after(container, LIMITS.max_seconds, stopped))
        try:
            cut = await self._read(container, queue)
            if cut:
                queue.put_nowait(_note(f"output cut at {LIMITS.max_output_bytes} bytes"))
            elif stopped.is_set():
                queue.put_nowait(_note(f"stopped after {LIMITS.max_seconds} s"))
            try:
                status = (await exited)['StatusCode']
            except aiodocker.DockerError:
                status = -1  # gone before Docker gave the status
            queue.put_nowait({"msgtype": "exitstatus", "exitstatus": status})
        finally:
            timer.cancel()
            exited.cancel()

    async def _stop_after(self, container, seconds, stopped):
        await asyncio.sleep(seconds)
        stopped.set()  # before the kill: the log can end before the kill call returns
        await self._kill(container)

    async def _read(self, container, queue):
        """Put the container's messages in `queue` until its log ends. Returns True when the output limit cut it:
        then the container is killed, and the rest of its log is read but not passed on."""
        sent = 0
        cut = False
        lines = self.read_docker_log_lines(container, max_line_length=LIMITS.max_output_bytes)
        async with contextlib.aclosing(lines):
            async for line in lines:
                if cut:
                    continue
                kmsg = _parse_line(line)
                if kmsg is None:
                    continue
                sent += _size(kmsg)
                if sent > LIMITS.max_output_bytes:
                    cut = True
                    await self._kill(container)
                    continue
                queue.put_nowait(kmsg)
        return cut

    async def _kill(self, container):
        try:
            await container.kill()
        except aiodocker.DockerError:
            pass  # it has ended already

    async def _remove(self, container):
        """Delete the container. It may be gone already (AutoRemove)."""
        try:
            await container.delete(force=True)
        except aiodocker.DockerError:
            pass

    async def read_docker_log_lines(self, container, max_line_length=1000000):
        """Reads the docker log line by line.

        When a line is longer, the docker api gives the line in chunks.
        This function combines the chunks into a line and returns one
        line at a time as an generator.

        Also includes a protection against very long lines: a line with
        more than max_line_length characters is returned in parts.
        """
        logs = container.log(stdout=True, stderr=True, follow=True)
        remaining = ""
        async with contextlib.aclosing(logs):
            async for line in logs:
                line = remaining + line
                remaining = ""
                if line.endswith("\n"):
                    yield line
                elif len(line) > max_line_length:
                    yield line
                else:
                    remaining = line
        if remaining:
            yield remaining

    def save_file(self, root, filename, contents):
        Path(root, filename).write_text(contents)

    async def start_container(self, image, command, root, env):
        docker = aiodocker.Docker()
        print('== starting a container ==')
        env_entries = [f'{k}={v}' for k, v in env.items()]  # always empty: rules.check_exec_message refuses env
        config = {
            'Cmd': command,
            'Image': image,
            # Our copy: the user ID and group ID of the Falcon service, not root. It owns the run folder.
            'User': f'{os.getuid()}:{os.getgid()}',
            'Env': ["PYTHONUNBUFFERED=1", "PYTHONDONTWRITEBYTECODE=1"] + env_entries,
            'HostConfig': {
                'Binds': [
                    root + ":/app"
                ],
                "Memory": 100*1024*1024,
                "CPUQuota": 50000,
                "CPUPeriod": 100000,
                # Added: learner code gets no network access.
                "NetworkMode": "none",
                # Our copy: no capabilities, a process limit, and Docker deletes the container when it ends.
                "CapDrop": ["ALL"],
                "PidsLimit": LIMITS.pids_limit,
                "AutoRemove": True,
            }
        }
        container = await docker.containers.create(
            config=config
        )
        await container.start()
        return container
