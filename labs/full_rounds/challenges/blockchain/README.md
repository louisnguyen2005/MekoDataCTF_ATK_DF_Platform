# Blockchain: FlagVault

Foundry project for Solidity 0.8.24. The challenge contract is a deliberately vulnerable reward vault. `withdraw()` reads the caller's credit, transfers that amount, and clears the credit after the external call. A receiver can re-enter while the original credit is still visible and withdraw repeatedly. `test/FlagVault.t.sol` contains a small exploit contract and checks that it drains more than it deposited.

The flag stays off-chain. A checker should award it only after the observer sees the team's total `Withdrawn` events exceed that team's `Deposited` events for the same vault address. Each team needs an isolated deployment and a fresh vault for each tick. The Solidity project is ready to compile; RPC provisioning and the ForcAD chain observer are not connected yet.

```sh
forge build
forge test -vv
```

Deploy a local test chain, then broadcast `DeployFlagVault.run()` with a funded key:

```sh
anvil --host 0.0.0.0
forge script script/Deploy.s.sol --rpc-url http://127.0.0.1:8545 --private-key "$PRIVATE_KEY" --broadcast
```

The script seeds the vault with 10 ETH so an attacker has liquidity to drain. The operator can call `seal()` after the round to stop further deposits and withdrawals. The Solidity build, exploit regression test, and deploy script are ready; per-team chain provisioning and the ForcAD flag observer remain to be wired into the competition environment.
