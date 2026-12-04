// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "../../common/interfaces/IERC20.sol";

/// @title Fixed_TokenVault: bản ĐÃ SỬA của Vuln_TokenVault
/// @notice Nhóm lỗi: không kiểm tra kết quả lời gọi (unchecked call) + ghép nối với token bên ngoài.
///         Sửa: kiểm tra cả cờ thành công lẫn giá trị bool trả về của transferFrom (kiểu SafeERC20).
/// @dev    Phỏng theo DeFiVulnLabs Returnvalue.sol (USDT không trả bool trên mạng chính được thay bằng lời gọi cấp thấp).
contract Fixed_TokenVault {
    IERC20 public immutable token;
    mapping(address => uint256) public balanceOf;

    constructor(IERC20 _token) {
        token = _token;
    }

    function deposit(uint256 amount) external {
        (bool ok, bytes memory ret) =
            address(token).call(abi.encodeWithSelector(IERC20.transferFrom.selector, msg.sender, address(this), amount));
        require(ok && (ret.length == 0 || abi.decode(ret, (bool))), "transferFrom failed"); // FIX: kiểm tra kết quả
        balanceOf[msg.sender] += amount;
    }

    function withdraw(uint256 amount) external {
        balanceOf[msg.sender] -= amount;
        require(token.transfer(msg.sender, amount), "transfer failed");
    }
}
