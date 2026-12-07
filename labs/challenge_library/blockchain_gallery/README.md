# Blockchain Gallery: 3 authored Solidity challenges

Round 3 adds [delegate-vault](delegate_vault/README.md), a smart contract storage takeover, and [bridge-replay](bridge_replay/README.md), a contract plus HTTP relayer setup. This gallery now has five authored Blockchain candidates. Neither new task has a chain observer or ForcAD registration yet.

Three isolated Foundry projects cover basic to intermediate contract flaws. Each keeps the flag in constructor-supplied `bytes32` state and reveals it only after the intended exploit condition. These are source and local-test candidates; they are not deployed to an RPC pool and have no ForcAD chain observer yet.

| ID | Level | Core bug | Exploit condition |
|---|---|---|---|
| `blockchain.uninitialized.registry` | Basic | Uninitialized owner | First caller initializes and claims the registry |
| `blockchain.reentrancy.escrow` | Intermediate | External call before balance update | Reentrant withdraw records payouts above the initial credit |
| `blockchain.oracle.spot-price` | Intermediate | Unauthenticated spot oracle | Manipulate price, overborrow, then reveal |

Each directory is a separate Foundry project. Build with `forge build`. `SECRET` is supplied at deployment and should be a per-team/per-tick commitment in a real runner. Keep chain IDs, RPCs, accounts, and state isolated per team. Do not put real event flags in committed source or test artifacts.

The challenge pack intentionally omits the platform-specific chain launcher and observer checker. Those must be designed before registering these entries with ForcAD: the checker needs a per-team instance identifier, deployment transaction, flag event/read path, RPC health, and expiry/cleanup rules.
