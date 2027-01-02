"""Playback-scoped HAOS PulseAudio bridge for the Bluadio app only."""

import asyncio
import json
import os
import re
import sys
from contextlib import asynccontextmanager

from .graph import NODE, Graph, Sink
from .ledger import Fault


def target(cards, sinks, adapter, address):
    """Match the BlueZ card and its own A2DP sink. Never use the default."""
    if not re.fullmatch(r"/org/bluez/hci[0-9]+", adapter):
        return None
    if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", address):
        return None
    device = address.replace(":", "_")
    path = f"{adapter}/dev_{device}"
    matches = [
        card
        for card in cards
        if card["properties"].get("bluez.path") == path
        and card["properties"].get("device.api") == "bluez"
        and card["properties"].get("device.string") == address
    ]
    if len(matches) != 1:
        return None
    owner = str(matches[0].get("owner_module"))
    if not owner.isdecimal() or int(owner) >= 0xFFFFFFFF:
        return None
    outputs = [
        sink["name"]
        for sink in sinks
        if str(sink.get("owner_module")) == owner
        and sink["properties"].get("bluetooth.protocol") == "a2dp_sink"
        and sink["name"] == f"bluez_sink.{device}.a2dp_sink"
    ]
    return outputs[0] if len(outputs) == 1 else None


async def stop(process):
    if process.returncode is None:
        try:
            process.kill()
        except ProcessLookupError:
            pass
    await process.wait()


async def listing(kind):
    process = await asyncio.create_subprocess_exec(
        "pactl",
        "--format=json",
        "list",
        kind,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        data, _ = await process.communicate()
        if process.returncode:
            raise OSError("PulseAudio unavailable")
        return json.loads(data)
    finally:
        await stop(process)


async def resolve(adapter, address):
    try:
        async with asyncio.timeout(8):
            while True:
                name = target(
                    await listing("cards"), await listing("sinks"), adapter, address
                )
                if name:
                    return name
                await asyncio.sleep(0.4)
    except TimeoutError:
        print(
            "No matching HAOS A2DP output. Check the speaker profile in ha audio info.",
            file=sys.stderr,
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print(
            "Cannot read HAOS audio. Check ha audio info and restart the app.",
            file=sys.stderr,
        )
    raise Fault("sink_missing")


class TunnelGraph(Graph):
    def __init__(self, adapter, address, name):
        super().__init__()
        self.identity = adapter, address
        self.name = name

    def sink(self, adapter, address):
        if (adapter, address) != self.identity:
            return None
        nodes = [(i, p) for i, p in self.props(NODE) if p.get("node.name") == self.name]
        if len(nodes) == 1:
            i, props = nodes[0]
            if props.get("media.class") == "Audio/Sink" and "object.serial" in props:
                return Sink(i, self.name, props["object.serial"], None)
        return None


@asynccontextmanager
async def playback_output(player):
    if os.environ.get("BLUADIO_HOST_AUDIO") != "true" or player.adapter.startswith(
        "pw-"
    ):
        yield
        return
    remote = await resolve(player.adapter, player.address.upper())
    if not player.valid():
        raise Fault("lease_expired")
    name = f"bluadio.haos.{player.token}"
    # The tunnel uses PA_STREAM_DONT_MOVE and the Supervisor client.conf.
    args = {
        "tunnel.mode": "sink",
        "target.object": remote,
        "reconnect.interval.ms": 0,
        "stream.props": {"node.name": name, "node.virtual": True},
    }
    process = await asyncio.create_subprocess_exec(
        "pw-cli",
        "-m",
        "load-module",
        "libpipewire-module-pulse-tunnel",
        json.dumps(args),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        player.graph = TunnelGraph(player.adapter, player.address, name)
        yield
    finally:
        await stop(process)
