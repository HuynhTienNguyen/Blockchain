// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Vuln_TrusterPool: vay chớp nhoáng token miễn phí, kèm một lời gọi tuỳ ý "tiện lợi" (heldout, CÓ LỖI)
/// @notice Sau khi chuyển khoản vay cho borrower, pool gọi target với data do người vay chọn, rồi kiểm tra đã được trả.
/// @dev    Port rút gọn từ Damn Vulnerable DeFi "truster" (Address.functionCall thay bằng lời gọi cấp thấp).
contract Vuln_TrusterPool {
    IERC20 public immutable token;

    constructor(IERC20 _token) {
        token = _token;
    }

    function flashLoan(uint256 amount, address borrower, address target, bytes calldata data) external returns (bool) {
        uint256 balanceBefore = token.balanceOf(address(this));
        require(token.transfer(borrower, amount), "transfer failed");
        (bool ok, bytes memory ret) = target.call(data);
        if (!ok) {
            assembly {
                revert(add(ret, 32), mload(ret))
            }
        }
        require(token.balanceOf(address(this)) >= balanceBefore, "repay failed");
        return true;
    }
}
