import asyncio
import base64
import json
from types import SimpleNamespace

import bedrock_protocol as bp
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

from players import Player, read_varint, write_varint

PROTOCOL = max(version.protocol for version in bp.ProtocolVersion.SUPPORTED_VERSIONS)


class Connection:
    def __init__(self, *incoming):
        self.incoming, self.sent = list(incoming), []

    async def send(self, data):
        self.sent.append(data)

    async def recv(self):
        if not self.incoming:
            raise EOFError
        return self.incoming.pop(0)


def player(*incoming):
    fake = Player("Fake0", 19132, PROTOCOL)
    fake.connection = Connection(*incoming)
    return fake


@pytest.mark.parametrize("value", [0, 1, 127, 128, 300, 2**32 - 1])
def test_varints_survive_a_round_trip(value):
    data = write_varint(value)
    assert read_varint(b"\xff" + data, 1) == (value, 1 + len(data))


def test_every_handler_matches_a_real_packet():
    fake = player()
    handlers = {name for name in vars(Player) if name.endswith("Packet")}
    assert handlers and handlers <= set(fake.packets)


@pytest.mark.parametrize("compressed", [False, True])
def test_received_packets_reach_their_handler(compressed):
    sender = player()
    sender.compressed = compressed
    asyncio.run(sender.send("PlayStatusPacket", status=bp.PlayStatus.LOGIN_SUCCESS))
    data = sender.connection.sent[0]
    fake = player(data if compressed else data * 2)
    fake.compressed, seen = compressed, []

    async def handle(packet):
        seen.append(packet.status)

    fake.PlayStatusPacket = handle
    with pytest.raises(EOFError):
        asyncio.run(fake.receive())
    assert seen == [bp.PlayStatus.LOGIN_SUCCESS] * (1 if compressed else 2)


def test_login_is_signed_with_the_players_key():
    key = ec.generate_private_key(ec.SECP384R1())
    for token in player().login(key):
        text, signature = token.rsplit(".", 1)
        raw = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
        r, s = int.from_bytes(raw[:48], "big"), int.from_bytes(raw[48:], "big")
        key.public_key().verify(encode_dss_signature(r, s), text.encode(), ec.ECDSA(hashes.SHA384()))
    claims = text.split(".")[1]
    assert json.loads(base64.urlsafe_b64decode(claims + "=" * (-len(claims) % 4)))["ThirdPartyName"] == "Fake0"


def test_only_corrections_for_the_player_move_it():
    fake = player()
    fake.position = "before"
    asyncio.run(fake.CorrectPlayerMovePredictionPacket(SimpleNamespace(prediction_type=None, pos="wrong")))
    assert fake.position == "before"
    player_type = bp.RewindType.PLAYER
    asyncio.run(fake.CorrectPlayerMovePredictionPacket(SimpleNamespace(prediction_type=player_type, pos="after")))
    assert fake.position == "after"


def test_a_refused_login_stops_the_player():
    with pytest.raises(RuntimeError, match="login refused"):
        asyncio.run(player().PlayStatusPacket(SimpleNamespace(status="full")))
