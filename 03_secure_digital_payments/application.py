import json
import hmac
import hashlib
import random

from squidasm.sim.stack.common import LogManager
from squidasm.sim.stack.program import Program, ProgramContext, ProgramMeta

from netqasm.sdk.qubit import Qubit


# Utility functions
def mac_bits(secret: bytes, merchant_id: str, length: int) -> list[int]:
    """m = MAC(C, M), returned as a list of `length` bits (length <= 256)."""
    tag = hmac.new(secret, merchant_id.encode(), hashlib.sha256).digest()
    bits = [(byte >> (7 - i)) & 1 for byte in tag for i in range(8)]
    return bits[:length]

def measure_in_basis(q: Qubit, basis_bit: int):
    if basis_bit == 0:
        q.H()
    return q.measure()

class TTPProgram(Program):
    PEER_CLIENT = "Client"
    PEER_MERCHANT = "Merchant"

    def __init__(self, length: int, client_db: dict[str, bytes]):
        self.logger = LogManager.get_stack_logger(self.__class__.__name__)
        self.length = length
        self.client_db = client_db      # C_id -> secret token C

    @property
    def meta(self) -> ProgramMeta:
        return ProgramMeta(
            name="ttp_program",
            csockets=[self.PEER_MERCHANT],
            epr_sockets=[self.PEER_CLIENT],
            max_qubits=1,
        )

    def run(self, context: ProgramContext):
        epr_socket = context.epr_sockets[self.PEER_CLIENT]
        csocket_merchant = context.csockets[self.PEER_MERCHANT]
        connection = context.connection

        # Step 2: Random bitstring b and basis string B
        B = [random.randint(0, 1) for _ in range(self.length)]
        b = []
        for j in range(self.length):
            q = epr_socket.create_keep(1)[0]
            # Step 3: Encode j-th element of b in the basis determined by j-th element of B
            r = measure_in_basis(q, B[j])

            # Step 4: Send quantum state P to Client
            yield from connection.flush()
            b.append(int(r))

        # Step 8: Receive {C_id, k, M} from Merchant
        msg = yield from csocket_merchant.recv()
        req = json.loads(msg)
        C_id, k, M = req["C_id"], req["k"], req["M"]

        # Step 9: Verification: accept iff k_j == b_j when m_j == B_j
        if C_id not in self.client_db:
            accepted = False
        else:
            m = mac_bits(self.client_db[C_id], M, self.length)
            accepted = all(k[j] == b[j] for j in range(self.length) if m[j] == B[j])

        csocket_merchant.send("ACCEPT" if accepted else "REJECT")

        return {"B": B, "b": b, "accepted": accepted}

class ClientProgram(Program):
    PEER_MERCHANT = "Merchant"
    PEER_TTP = "TTP"

    def __init__(self, C_id: str, C: bytes, length: int, forge: bool = False):
        self.logger = LogManager.get_stack_logger(self.__class__.__name__)
        self.C_id = C_id                # Client's public ID
        self.C = C                      # Client's secret token received by TTP
        self.length = length
        self.forge = forge              # if True: client uses a wrong secret (attack demo)
        

    @property
    def meta(self) -> ProgramMeta:
        return ProgramMeta(
            name="client_program",
            csockets=[self.PEER_MERCHANT],
            epr_sockets=[self.PEER_TTP],
            max_qubits=1,
        )

    def run(self, context: ProgramContext):
        csocket_merchant = context.csockets["Merchant"]
        epr_socket = context.epr_sockets["TTP"]
        connection = context.connection

        # Step 1: Receive merchant id M
        M = yield from csocket_merchant.recv()

        secret = b"wrong-secret" if self.forge else self.C
        # Step 5: Calculate m = MAC(C, M)
        m = mac_bits(secret, M, self.length)

        k = []
        for j in range(self.length):
            # Step 4: Receive quantum state P from TTP
            q = epr_socket.recv_keep(1)[0]
            # Step 6: Measure state P to obtain the result k
            r = measure_in_basis(q, m[j])

            yield from connection.flush()
            k.append(int(r))

        # Step 7: Send{C_id, k} to merchant
        csocket_merchant.send(json.dumps({"C_id": self.C_id, "k": k}))

        # Receive the payment status
        verdict = yield from csocket_merchant.recv()

        return {"m": m, "k": k, "verdict": verdict}

class MerchantProgram(Program):
    PEER_CLIENT = "Client"
    PEER_TTP = "TTP"

    def __init__(self, M: str):
        self.logger = LogManager.get_stack_logger(self.__class__.__name__)
        self.M = M                      # Merchant's public ID

    @property
    def meta(self) -> ProgramMeta:
        return ProgramMeta(
            name="merchant_program",
            csockets=[self.PEER_CLIENT, self.PEER_TTP],
            epr_sockets=[],
            max_qubits=1,
        )

    def run(self, context: ProgramContext):
        cs_client = context.csockets[self.PEER_CLIENT]
        cs_ttp = context.csockets[self.PEER_TTP]

        # Step 1: Send merchant id to client
        cs_client.send(self.M)

        # Step 7: Receive {C_id, k} from client
        msg = yield from cs_client.recv()
        data = json.loads(msg)

        # Step 8: Forward {C_id, k, M} to TTP
        cs_ttp.send(json.dumps({"C_id": data["C_id"], "k": data["k"], "M": self.M}))

        # Receive payment status and relay it to the client
        verdict = yield from cs_ttp.recv()
        cs_client.send(verdict)

        return {"verdict": verdict}
