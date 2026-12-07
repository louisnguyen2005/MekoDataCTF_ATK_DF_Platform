// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
contract DelegateVaultChallenge {
    address public owner;
    bytes32 private immutable secret;
    constructor(bytes32 secret_) { owner = msg.sender; secret = secret_; }
    function runModule(address module, bytes calldata data) external {
        (bool ok,) = module.delegatecall(data);
        require(ok, "module failed");
    }
    function claim() external view returns (bytes32) {
        require(msg.sender == owner, "not owner");
        return secret;
    }
}
