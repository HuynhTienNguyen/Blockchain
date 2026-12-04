// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title IFlashLender / IFlashBorrower: giao diện Solidity của dataset/common/FlashLender.vy
interface IFlashLender {
    function token() external view returns (address);
    function flashFee(uint256 amount) external view returns (uint256);
    function flashLoan(address receiver, uint256 amount, bytes calldata data) external returns (bool);
}

/// Người vay phải tự chuyển trả `amount + fee` cho lender bên trong onFlashLoan (mô hình "push").
interface IFlashBorrower {
    function onFlashLoan(address initiator, uint256 amount, uint256 fee, bytes calldata data) external returns (bool);
}
