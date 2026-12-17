// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract PdfRegistry {
    mapping(address => mapping(bytes32 => uint256)) private registrations;

    event PdfRegistered(address indexed sender, bytes32 indexed digest, uint256 blockNumber);

    function registerPdf(bytes32 digest) external {
        require(digest != bytes32(0), "Empty digest");
        require(registrations[msg.sender][digest] == 0, "Already registered");

        registrations[msg.sender][digest] = block.number;
        emit PdfRegistered(msg.sender, digest, block.number);
    }

    function getRegistration(address sender, bytes32 digest) external view returns (bool found, uint256 blockNumber) {
        blockNumber = registrations[sender][digest];
        found = blockNumber != 0;
    }
}
