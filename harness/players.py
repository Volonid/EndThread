"""Fake players that join a server and walk in circles: python players.py PORT PROTOCOL NAME..."""

import asyncio
import base64
import importlib
import json
import struct
import sys
import time
import uuid
import zlib
from math import cos, radians, sin

import bedrock_protocol as bp
import nethernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

SPEED = 0.2
TURN = 3


def write_varint(value):
    out = bytearray()
    while value >= 0x80:
        out.append(value & 0x7F | 0x80)
        value >>= 7
    return bytes(out + bytes([value]))


def read_varint(data, at):
    value = shift = 0
    while True:
        byte = data[at]
        at += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if byte < 0x80:
            return value, at


def encode(data):
    return base64.b64encode(data).decode()


class Player:
    def __init__(self, name, port, protocol):
        self.name, self.address = name, f"127.0.0.1:{port}"
        self.protocol = bp.ProtocolVersion.get(protocol).protocol
        self.codec = importlib.import_module(f"bedrock_protocol.v{self.protocol}")
        self.packets = {packet.__name__: packet for packet in self.codec.packets.values()}
        self.compressed = False
        self.spawned = asyncio.Event()

    async def play(self):
        key = ec.generate_private_key(ec.SECP384R1())
        token, client_data = self.login(key)
        async with nethernet.connect(
            self.address, identity_signer=nethernet.PlayerSigner(token, key)
        ) as self.connection:
            auth = json.dumps({"Token": token, "AuthenticationType": 2}).encode()
            self.request = b"".join(struct.pack("<I", len(part)) + part for part in (auth, client_data.encode()))
            await self.send("RequestNetworkSettingsPacket", client_network_version=self.protocol)
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(self.receive())
                tasks.create_task(self.walk())

    def login(self, key):
        der = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        public = encode(der)

        def sign(claims):
            parts = [json.dumps(part).encode() for part in ({"alg": "ES384", "x5u": public}, claims)]
            text = b".".join(base64.urlsafe_b64encode(part).rstrip(b"=") for part in parts)
            r, s = decode_dss_signature(key.sign(text, ec.ECDSA(hashes.SHA384())))
            signature = base64.urlsafe_b64encode(r.to_bytes(48, "big") + s.to_bytes(48, "big")).rstrip(b"=")
            return (text + b"." + signature).decode()

        token = {"cpk": public, "exp": int(time.time()) + 86400, "leguuid": str(uuid.uuid4())}
        data = {"ThirdPartyName": self.name, "DeviceOS": -1, "SkinData": encode(b"\x80\x80\x80\xff" * 4096)}
        data |= {"SkinImageWidth": 64, "SkinImageHeight": 64, "CapeImageWidth": 0, "CapeImageHeight": 0}
        return sign(token), sign(data)

    async def send(self, name, **fields):
        packet = self.packets[name](**fields)
        body = write_varint(packet.ID) + self.codec.encode(packet)
        batch = write_varint(len(body)) + body
        await self.connection.send(b"\xff" + batch if self.compressed else batch)

    async def receive(self):
        while True:
            data = await self.connection.recv()
            if self.compressed:
                data = data[1:] if data[0] == 0xFF else zlib.decompress(data[1:], wbits=-15)
            at = 0
            while at < len(data):
                size, at = read_varint(data, at)
                header, body = read_varint(data, at)
                at += size
                packet = self.codec.packets.get(header & 0x3FF)
                if packet and (handle := getattr(self, packet.__name__, None)):
                    await handle(self.codec.decode(packet, bytes(data[body:at])))

    async def walk(self):
        await self.spawned.wait()
        await self.send("SetLocalPlayerAsInitializedPacket", player_id=self.id)
        inputs = self.packets["PlayerAuthInputPacket"].InputData
        forward, tick, start = bp.Vec2(x=0.0, y=1.0), 0, time.monotonic()
        while True:
            yaw = tick * TURN % 360 - 180
            step = bp.Vec3(x=-sin(radians(yaw)) * SPEED, y=0.0, z=cos(radians(yaw)) * SPEED)
            self.position = bp.Vec3(x=self.position.x + step.x, y=self.position.y, z=self.position.z + step.z)
            await self.send(
                "PlayerAuthInputPacket",
                pos=self.position,
                rot=bp.Vec2(x=0.0, y=yaw),
                y_head_rot=yaw,
                pos_delta=step,
                move=forward,
                raw_move_vector=forward,
                input_data=[inputs.UP] + [inputs.HANDLED_TELEPORT] * self.teleported,
                input_mode=bp.InputMode.MOUSE,
                play_mode=bp.ClientPlayMode.NORMAL,
                new_interaction_model=bp.NewInteractionModel.CLASSIC,
                client_tick=tick,
                player_block_actions=None,
            )
            self.teleported = False
            tick += 1
            await asyncio.sleep(start + tick / 20 - time.monotonic())

    async def NetworkSettingsPacket(self, packet):
        self.compressed = True
        await self.send("LoginPacket", client_network_version=self.protocol, connection_request=self.request)

    async def ServerToClientHandshakePacket(self, packet):
        await self.send("ClientToServerHandshakePacket")

    async def PlayStatusPacket(self, packet):
        if packet.status == bp.PlayStatus.LOGIN_SUCCESS:
            await self.send("ClientCacheStatusPacket", enabled=False)
        elif packet.status == bp.PlayStatus.PLAYER_SPAWN:
            await self.loading_screen(bp.ServerboundLoadingScreenPacketType.END_LOADING_SCREEN)
            self.spawned.set()
        else:
            raise RuntimeError(f"login refused: {packet.status!r}")

    async def loading_screen(self, state):
        await self.send("ServerboundLoadingScreenPacket", serverbound_loading_screen_packet_type=state)

    async def ResourcePacksInfoPacket(self, packet):
        response = self.packets["ResourcePackClientResponsePacket"]
        await self.send("ResourcePackClientResponsePacket", response=response.DownloadingFinished())

    async def ResourcePackStackPacket(self, packet):
        response = self.packets["ResourcePackClientResponsePacket"]
        await self.send("ResourcePackClientResponsePacket", response=response.ResourcePackStackFinished())

    async def StartGamePacket(self, packet):
        self.id, self.position, self.teleported = packet.runtime_id, packet.pos, False
        await self.loading_screen(bp.ServerboundLoadingScreenPacketType.START_LOADING_SCREEN)
        await self.send("RequestChunkRadiusPacket", chunk_radius=4, max_chunk_radius=5)

    async def MovePlayerPacket(self, packet):
        if packet.player_id == self.id:
            self.position = packet.pos
            self.teleported = packet.reset_position == bp.PlayerPositionModeComponent.PositionMode.TELEPORT

    async def CorrectPlayerMovePredictionPacket(self, packet):
        if packet.prediction_type == bp.RewindType.PLAYER:
            self.position = packet.pos

    async def DisconnectPacket(self, packet):
        raise RuntimeError(f"{self.name} was disconnected: {packet.reason!r}")


async def main(port, protocol, *names):
    async with asyncio.TaskGroup() as tasks:
        for name in names:
            tasks.create_task(Player(name, port, int(protocol)).play())
            await asyncio.sleep(0.1)


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))
