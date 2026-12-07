# blockchain.bridge-replay

This setup combines a Solidity verifier and an HTTP relayer. The relayer issues vouchers only for source chain 1. The contract verifies a signature over nonce and recipient while omitting the source-chain domain. Submit the voucher as source chain 2, then call `claim`.

Build with `forge build`; install `requirements.txt`, set a disposable `RELAYER_PRIVATE_KEY`, and run `python relayer.py`. Deploy with the relayer's public address and a per-team flag commitment. Isolate each team's relayer key, contract, RPC, and state. A chain observer and ForcAD checker are still required before competition use.
