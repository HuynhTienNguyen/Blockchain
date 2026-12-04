// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Fixed_Escrow: bản ĐÃ SỬA của Vuln_Escrow
/// @notice Nhóm lỗi: trạng thái.
///         Sửa: xoá từng operator đã ghi trong operatorList trước khi xoá struct.
/// @dev    Phỏng theo DeFiVulnLabs Struct-deletion.sol (thêm token và quyền rút để lỗi có hậu quả tài chính).
contract Fixed_Escrow {
    struct Order {
        address owner;
        uint256 amount;
        mapping(address => bool) operators;
        address[] operatorList;
    }

    IERC20 public immutable token;
    mapping(uint256 => Order) private orders;

    constructor(IERC20 _token) {
        token = _token;
    }

    function orderOf(uint256 id) external view returns (address owner, uint256 amount) {
        return (orders[id].owner, orders[id].amount);
    }

    function isOperator(uint256 id, address account) external view returns (bool) {
        return orders[id].operators[account];
    }

    function open(uint256 id, uint256 amount) external {
        Order storage o = orders[id];
        require(o.owner == address(0), "id taken");
        o.owner = msg.sender;
        o.amount = amount;
        require(token.transferFrom(msg.sender, address(this), amount), "transferFrom failed");
    }

    function setOperator(uint256 id, address account) external {
        Order storage o = orders[id];
        require(o.owner == msg.sender, "not owner");
        o.operators[account] = true;
        o.operatorList.push(account);
    }

    /// Chủ đơn hoặc operator rút toàn bộ tiền của đơn về `to`, đơn bị đóng.
    function withdrawTo(uint256 id, address to) external {
        Order storage o = orders[id];
        require(o.owner != address(0), "no order");
        require(msg.sender == o.owner || o.operators[msg.sender], "not allowed");
        uint256 amount = o.amount;
        _close(id);
        require(token.transfer(to, amount), "transfer failed");
    }

    function _close(uint256 id) internal {
        Order storage o = orders[id];
        for (uint256 i = 0; i < o.operatorList.length; i++) {
            delete o.operators[o.operatorList[i]]; // FIX: xoá mapping bên trong trước
        }
        delete orders[id];
    }
}
