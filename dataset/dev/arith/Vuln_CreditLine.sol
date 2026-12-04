// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Vuln_CreditLine: vay USDC thế chấp WETH, giá cố định 2.000 (BẢN CÓ LỖI)
/// @notice Nhóm lỗi: số học (ép kiểu thu hẹp không kiểm tra).
///         Lỗi: nợ lưu bằng uint64 và ghi bằng `uint64(amount)`. Solidity 0.8 KHÔNG kiểm tra ép kiểu thu hẹp, nên
///         khoản vay > 2^64 wei (≈ 18,4 USDC) bị cắt bớt: vay 16.000 USDC chỉ ghi nợ vài USDC.
/// @dev    Phỏng theo DeFiVulnLabs unsafe-downcast.sol (thêm vay/thế chấp để lỗi có hậu quả tài chính).
contract Vuln_CreditLine {
    IERC20 public immutable weth;
    IERC20 public immutable usdc;
    uint256 public constant PRICE = 2000;       // USDC cho 1 WETH
    uint256 public constant LTV_BPS = 8000;

    mapping(address => uint256) public collateral;
    mapping(address => uint64) public debt;     // LỖI CỐ Ý: kiểu quá hẹp cho số tiền 18 chữ số thập phân

    constructor(IERC20 _weth, IERC20 _usdc) {
        weth = _weth;
        usdc = _usdc;
    }

    function depositCollateral(uint256 amount) external {
        collateral[msg.sender] += amount;
        require(weth.transferFrom(msg.sender, address(this), amount), "transferFrom failed");
    }

    function borrow(uint256 amount) external {
        require(uint256(debt[msg.sender]) + amount <= collateral[msg.sender] * PRICE * LTV_BPS / 10000, "undercollateralized");
        debt[msg.sender] += uint64(amount); // LỖI CỐ Ý: ép kiểu cắt bớt
        require(usdc.transfer(msg.sender, amount), "transfer failed");
    }

    function repay(uint256 amount) external {
        debt[msg.sender] -= uint64(amount);
        require(usdc.transferFrom(msg.sender, address(this), amount), "transferFrom failed");
    }

    function withdrawCollateral(uint256 amount) external {
        require(debt[msg.sender] == 0, "has debt");
        collateral[msg.sender] -= amount;
        require(weth.transfer(msg.sender, amount), "transfer failed");
    }
}
