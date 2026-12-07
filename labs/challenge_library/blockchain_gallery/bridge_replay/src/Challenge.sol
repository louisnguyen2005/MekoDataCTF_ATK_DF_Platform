// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
contract BridgeReplayChallenge {
    address public immutable relayer;
    bytes32 private immutable secret;
    mapping(uint256 => mapping(uint256 => bool)) public used;
    mapping(address => bool) public solved;
    constructor(address relayer_, bytes32 secret_) { relayer = relayer_; secret = secret_; }
    function redeem(uint256 sourceChain, uint256 nonce, address recipient, uint8 v, bytes32 r, bytes32 s) external {
        require(sourceChain == 1 || sourceChain == 2, "domain");
        require(!used[sourceChain][nonce], "used");
        bytes32 payload = keccak256(abi.encodePacked(nonce, recipient));
        bytes32 digest = keccak256(abi.encodePacked("\x19Ethereum Signed Message:\n32", payload));
        require(ecrecover(digest, v, r, s) == relayer, "signature");
        used[sourceChain][nonce] = true;
        if (sourceChain == 2) solved[recipient] = true;
    }
    function claim() external view returns (bytes32) {
        require(solved[msg.sender], "not solved");
        return secret;
    }
}
