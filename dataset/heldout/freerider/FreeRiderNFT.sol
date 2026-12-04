// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title FreeRiderNFT: NFT tối giản (support của heldout freerider)
/// @notice Chỉ những phần cần cho chợ NFT: mint, ownerOf, approve/setApprovalForAll, transferFrom.
///         Không có lỗi riêng.
contract FreeRiderNFT {
    address public immutable minter;
    mapping(uint256 => address) public ownerOf;
    mapping(uint256 => address) public getApproved;
    mapping(address => mapping(address => bool)) public isApprovedForAll;

    event Transfer(address indexed from, address indexed to, uint256 indexed id);

    constructor() {
        minter = msg.sender;
    }

    function mint(address to, uint256 id) external {
        require(msg.sender == minter, "only minter");
        require(ownerOf[id] == address(0), "minted");
        ownerOf[id] = to;
        emit Transfer(address(0), to, id);
    }

    function approve(address spender, uint256 id) external {
        require(msg.sender == ownerOf[id], "not owner");
        getApproved[id] = spender;
    }

    function setApprovalForAll(address operator, bool approved) external {
        isApprovedForAll[msg.sender][operator] = approved;
    }

    function transferFrom(address from, address to, uint256 id) external {
        require(ownerOf[id] == from && from != address(0), "wrong from");
        require(msg.sender == from || isApprovedForAll[from][msg.sender] || getApproved[id] == msg.sender,
                "not authorized");
        delete getApproved[id];
        ownerOf[id] = to;
        emit Transfer(from, to, id);
    }
}
