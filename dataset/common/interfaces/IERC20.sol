// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title IERC20: giao diện để contract Solidity dùng token ERC20 viết bằng Vyper (dataset/common/ERC20.vy)
interface IERC20 {
    event Transfer(address indexed sender, address indexed receiver, uint256 value);
    event Approval(address indexed owner, address indexed spender, uint256 value);

    function totalSupply() external view returns (uint256);
    function balanceOf(address account) external view returns (uint256);
    function allowance(address owner, address spender) external view returns (uint256);
    function transfer(address to, uint256 value) external returns (bool);
    function transferFrom(address from, address to, uint256 value) external returns (bool);
    function approve(address spender, uint256 value) external returns (bool);
}
