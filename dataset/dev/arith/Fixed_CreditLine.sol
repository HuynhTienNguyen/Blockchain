// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Fixed_CreditLine: bản ĐÃ SỬA của Vuln_CreditLine
/// @notice Nhóm lỗi: số học (ép kiểu thu hẹp không kiểm tra).
///         Sửa: dùng uint256 nhất quán, không ép kiểu thu hẹp.
/// @dev    Phỏng theo DeFiVulnLabs unsafe-downcast.sol (thêm vay/thế chấp để lỗi có hậu quả tài chính).
contract Fixed_CreditLine {
    IERC20 public immutable weth;
    IERC20 public immutable usdc;
    uint256 public constant PRICE = 2000;       // USDC cho 1 WETH
    uint256 public constant LTV_BPS = 8000;

    mapping(address => uint256) public collateral;
    mapping(address => uint256) public debt;    // FIX: đủ rộng cho số tiền 18 chữ số thập phân

    constructor(IERC20 _weth, IERC20 _usdc) {
        weth = _weth;
        usdc = _usdc;
    }

    function depositCollateral(uint256 amount) external {
        collateral[msg.sender] += amount;
        require(weth.transferFrom(msg.sender, address(this), amount), "transferFrom failed");
    }

    function borrow(uint256 amount) external {
        require(debt[msg.sender] + amount <= collateral[msg.sender] * PRICE * LTV_BPS / 10000, "undercollateralized");
        debt[msg.sender] += amount; // FIX: không ép kiểu
        require(usdc.transfer(msg.sender, amount), "transfer failed");
    }

    function repay(uint256 amount) external {
        debt[msg.sender] -= amount;
        require(usdc.transferFrom(msg.sender, address(this), amount), "transferFrom failed");
    }

    function withdrawCollateral(uint256 amount) external {
        require(debt[msg.sender] == 0, "has debt");
        collateral[msg.sender] -= amount;
        require(weth.transfer(msg.sender, amount), "transfer failed");
    }
}
