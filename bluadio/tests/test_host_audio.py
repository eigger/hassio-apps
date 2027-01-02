"""Run against the patched app package, never the standalone installation."""

import asyncio
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bluadio import haos_audio as audio
from bluadio.ledger import Fault

ROOT = "/org/bluez/hci0"
ADDRESS = "11:22:33:44:55:66"
NAME = "bluez_sink.11_22_33_44_55_66.a2dp_sink"


class HostAudio(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.card = {
            "properties": {
                "bluez.path": ROOT + "/dev_11_22_33_44_55_66",
                "device.api": "bluez",
                "device.string": ADDRESS,
            },
            "owner_module": "4",
        }
        self.sink = {
            "owner_module": 4,
            "name": NAME,
            "properties": {"bluetooth.protocol": "a2dp_sink"},
        }
        self.player = SimpleNamespace(
            adapter=ROOT, address=ADDRESS, token="unique", valid=lambda: True
        )

    def test_exact_target(self):
        self.assertEqual(audio.target([self.card], [self.sink], ROOT, ADDRESS), NAME)
        for cards, sinks, adapter in (
            ([self.card], [self.sink], ROOT + "1"),
            ([self.card] * 2, [self.sink], ROOT),
            ([self.card], [self.sink] * 2, ROOT),
            ([self.card], [dict(self.sink, name="default")], ROOT),
            ([self.card], [dict(self.sink, owner_module=5)], ROOT),
            (
                [self.card],
                [dict(self.sink, properties={"bluetooth.protocol": "hfp"})],
                ROOT,
            ),
        ):
            self.assertIsNone(audio.target(cards, sinks, adapter, ADDRESS))

    async def test_local_and_legacy_bypass(self):
        with patch.object(audio, "resolve") as resolve:
            for setting, adapter in (("false", ROOT), ("true", "pw-output")):
                self.player.adapter = adapter
                with patch.dict(os.environ, BLUADIO_HOST_AUDIO=setting):
                    async with audio.playback_output(self.player):
                        pass
            resolve.assert_not_called()

    @patch.dict(os.environ, BLUADIO_HOST_AUDIO="true")
    async def test_recheck_lease(self):
        self.player.valid = lambda: False
        with (
            patch.object(audio, "resolve", return_value=NAME),
            patch.object(asyncio, "create_subprocess_exec") as spawn,
        ):
            with self.assertRaises(Fault):
                async with audio.playback_output(self.player):
                    self.fail()
            spawn.assert_not_called()

    @patch.dict(os.environ, BLUADIO_HOST_AUDIO="true")
    async def test_cancel_and_route(self):
        proc = SimpleNamespace(
            returncode=None, wait=AsyncMock(), kill=unittest.mock.Mock()
        )
        with (
            patch.object(audio, "resolve", return_value=NAME),
            patch.object(asyncio, "create_subprocess_exec", return_value=proc) as spawn,
        ):
            with self.assertRaises(asyncio.CancelledError):
                async with audio.playback_output(self.player):
                    args = audio.json.loads(spawn.call_args.args[-1])
                    self.assertEqual(args["target.object"], NAME)
                    graph = self.player.graph
                    props = args["stream.props"] | {
                        "media.class": "Audio/Sink",
                        "object.serial": 9,
                    }
                    graph.apply(
                        [{"id": 2, "type": audio.NODE, "info": {"props": props}}]
                    )
                    self.assertIsNone(graph.sink(ROOT + "1", ADDRESS))
                    self.assertEqual(graph.sink(ROOT, ADDRESS).serial, 9)
                    graph.apply([{"id": 2, "info": None}])
                    self.assertIsNone(graph.sink(ROOT, ADDRESS))
                    raise asyncio.CancelledError
            proc.kill.assert_called_once()
            proc.wait.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
