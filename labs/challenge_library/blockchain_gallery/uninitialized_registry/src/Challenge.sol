// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

contract RegistryChallenge {
    address public owner;
    bool public initialized;
    bytes32 private immutable secret;

    constructor(bytes32 secret_) { secret = secret_; }

    // Deliberately left public and callable after deployment.
    function initialize() external {
        require(!initialized, "initialized");
        owner = msg.sender;
        initialized = true;
    }

    function claim() external view returns (bytes32) {
        require(initialized && msg.sender == owner, "not owner");
        return secret;
    }
}
