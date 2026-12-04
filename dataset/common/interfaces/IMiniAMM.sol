// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title IMiniAMM: giao diện Solidity của pool x·y=k dataset/common/MiniAMM.vy
interface IMiniAMM {
    function token0() external view returns (address);
    function token1() external view returns (address);
    function reserve0() external view returns (uint256);
    function reserve1() external view returns (uint256);
    function getAmountOut(address tokenIn, uint256 amountIn) external view returns (uint256);
    function swap(address tokenIn, uint256 amountIn, uint256 minOut) external returns (uint256);
    function addLiquidity(uint256 amount0, uint256 amount1) external returns (uint256);
    function removeLiquidity(uint256 shares) external returns (uint256, uint256);
    /// Giá token0 tính theo token1, nhân 1e18. KHÔNG an toàn để làm oracle.
    function getSpotPrice() external view returns (uint256);
}
