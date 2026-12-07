// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "../src/FlagVault.sol";

interface Vm {
    function startBroadcast() external;
    function stopBroadcast() external;
}

contract DeployFlagVault {
    Vm private constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));

    function run() external {
        vm.startBroadcast();
        new FlagVault{value: 10 ether}();
        vm.stopBroadcast();
    }
}
