import logging
import os
import numpy

from squidasm.run.stack.config import StackNetworkConfig
from squidasm.run.stack.run import run

from application import ClientProgram, MerchantProgram, TTPProgram


def run_protocol(cfg, length=16, forge=False, num_times=1):
    C_id = "client-001"
    C = b"secret-token-4"
    M = "merchant-002"

    # Create instances of programs to run
    programs = {
        "TTP": TTPProgram(length, client_db={C_id: C}),
        "Client": ClientProgram(C_id, C, length, forge=forge),
        "Merchant": MerchantProgram(M),
    }
    
    results = run(config=cfg, programs=programs, num_times=num_times)
    return results


if __name__ == "__main__":
    # import network configuration from config file
    current_dir = os.path.dirname(os.path.abspath(__file__))
    cfg_file_path = os.path.join(current_dir, "config.yaml")
    cfg = StackNetworkConfig.from_file(cfg_file_path)

    num_times=5
    ttp_res, client_res, merchant_res = run_protocol(cfg, length=16, forge=False, num_times=num_times)
    print("\nHonest client:")
    for t, c in zip(ttp_res, client_res):
        print("  TTP accepted:", t["accepted"], "| client verdict:", c["verdict"])

    num_times=25
    ttp_res, client_res, merchant_res = run_protocol(cfg, length=16, forge=True, num_times=num_times)
    print("\nForged MAC:")
    acc = sum(t["accepted"] for t in ttp_res)
    print(f"accepted {acc}/{num_times} runs")
