# Báo cáo kiểm định dataset

Sinh tự động bởi `python -m core.datapipe validate --run-tests`. Định nghĩa các kiểm tra: `dataset/METHODS.md`.

- Kết quả: **ĐẠT** – 0 lỗi, 0 cảnh báo
- Số file có nhãn: 49 (46 mẫu, 3 support)
- Biên dịch được: 49/49
- Nhãn đã kiểm chứng bằng test: 46/46

## Từng file

| Split | File | Vai trò | Ngôn ngữ | Có lỗi | Lớp RQ1 | Biên dịch | Kiểm chứng |
|---|---|---|---|---|---|---|---|
| dev | `access/Fixed_Treasury.sol` | sample | solidity | 0 | ngon_ngu_evm | solidity 0.8.28 | ✅ |
| dev | `access/Fixed_Treasury.vy` | sample | vyper | 0 | ngon_ngu_evm | vyper 0.4.3 | ✅ |
| dev | `access/Vuln_Treasury.sol` | sample | solidity | 1 | ngon_ngu_evm | solidity 0.8.28 | ✅ |
| dev | `access/Vuln_Treasury.vy` | sample | vyper | 1 | ngon_ngu_evm | vyper 0.4.3 | ✅ |
| dev | `arith/Fixed_CreditLine.sol` | sample | solidity | 0 | so_hoc | solidity 0.8.28 | ✅ |
| dev | `arith/Fixed_TimeLock.sol` | sample | solidity | 0 | so_hoc | solidity 0.7.6 | ✅ |
| dev | `arith/Vuln_CreditLine.sol` | sample | solidity | 1 | so_hoc | solidity 0.8.28 | ✅ |
| dev | `arith/Vuln_TimeLock.sol` | sample | solidity | 1 | so_hoc | solidity 0.7.6 | ✅ |
| dev | `composability/Fixed_FeeVault.vy` | sample | vyper | 0 | lap_ghep, so_hoc | vyper 0.4.3 | ✅ |
| dev | `composability/Fixed_Leverage.vy` | sample | vyper | 0 | lap_ghep, lien_contract, ngon_ngu_evm | vyper 0.4.3 | ✅ |
| dev | `composability/Vuln_FeeVault.vy` | sample | vyper | 1 | lap_ghep, so_hoc | vyper 0.4.3 | ✅ |
| dev | `composability/Vuln_Leverage.vy` | sample | vyper | 1 | lap_ghep, lien_contract, ngon_ngu_evm | vyper 0.4.3 | ✅ |
| dev | `flashloan/Fixed_RewardPool.vy` | sample | vyper | 0 | kinh_te, lap_ghep | vyper 0.4.3 | ✅ |
| dev | `flashloan/Vuln_RewardPool.vy` | sample | vyper | 1 | kinh_te, lap_ghep | vyper 0.4.3 | ✅ |
| dev | `governance/Fixed_Council.vy` | sample | vyper | 0 | quan_tri, ngon_ngu_evm | vyper 0.4.3 | ✅ |
| dev | `governance/Fixed_Governor.vy` | sample | vyper | 0 | quan_tri, trang_thai | vyper 0.4.3 | ✅ |
| dev | `governance/Vuln_Council.vy` | sample | vyper | 1 | quan_tri, ngon_ngu_evm | vyper 0.4.3 | ✅ |
| dev | `governance/Vuln_Governor.vy` | sample | vyper | 1 | quan_tri, trang_thai | vyper 0.4.3 | ✅ |
| dev | `inflation/Fixed_Vault.vy` | sample | vyper | 0 | so_hoc, kinh_te | vyper 0.4.3 | ✅ |
| dev | `inflation/Vuln_Vault.vy` | sample | vyper | 1 | so_hoc, kinh_te | vyper 0.4.3 | ✅ |
| dev | `oracle/Fixed_FeedLending.vy` | sample | vyper | 0 | nguon_gia | vyper 0.4.3 | ✅ |
| dev | `oracle/Fixed_SpotLending.vy` | sample | vyper | 0 | nguon_gia, kinh_te | vyper 0.4.3 | ✅ |
| dev | `oracle/Vuln_FeedLending.vy` | sample | vyper | 1 | nguon_gia | vyper 0.4.3 | ✅ |
| dev | `oracle/Vuln_SpotLending.vy` | sample | vyper | 1 | nguon_gia, kinh_te | vyper 0.4.3 | ✅ |
| dev | `reentrancy/Fixed_Bank.vy` | sample | vyper | 0 | ngon_ngu_evm, trang_thai | vyper 0.4.3 | ✅ |
| dev | `reentrancy/Fixed_EthVault.vy` | sample | vyper | 0 | trang_thai, lien_contract | vyper 0.4.3 | ✅ |
| dev | `reentrancy/VaultLender.vy` | support | vyper | 0 | trang_thai, lien_contract | vyper 0.4.3 | – |
| dev | `reentrancy/Vuln_Bank.vy` | sample | vyper | 1 | ngon_ngu_evm, trang_thai | vyper 0.4.3 | ✅ |
| dev | `reentrancy/Vuln_EthVault.vy` | sample | vyper | 1 | trang_thai, lien_contract | vyper 0.4.3 | ✅ |
| dev | `rounding/Fixed_RoundingVault.vy` | sample | vyper | 0 | so_hoc | vyper 0.4.3 | ✅ |
| dev | `rounding/Vuln_RoundingVault.vy` | sample | vyper | 1 | so_hoc | vyper 0.4.3 | ✅ |
| dev | `slippage/Fixed_Zapper.vy` | sample | vyper | 0 | kinh_te, lap_ghep | vyper 0.4.3 | ✅ |
| dev | `slippage/Vuln_Zapper.vy` | sample | vyper | 1 | kinh_te, lap_ghep | vyper 0.4.3 | ✅ |
| dev | `state/Fixed_Escrow.sol` | sample | solidity | 0 | trang_thai | solidity 0.8.28 | ✅ |
| dev | `state/Fixed_SelfTransferBank.sol` | sample | solidity | 0 | trang_thai, so_hoc | solidity 0.8.28 | ✅ |
| dev | `state/Vuln_Escrow.sol` | sample | solidity | 1 | trang_thai | solidity 0.8.28 | ✅ |
| dev | `state/Vuln_SelfTransferBank.sol` | sample | solidity | 1 | trang_thai, so_hoc | solidity 0.8.28 | ✅ |
| dev | `unchecked/Fixed_Exchange.vy` | sample | vyper | 0 | ngon_ngu_evm | vyper 0.4.3 | ✅ |
| dev | `unchecked/Fixed_TokenVault.sol` | sample | solidity | 0 | ngon_ngu_evm, lap_ghep | solidity 0.8.28 | ✅ |
| dev | `unchecked/Vuln_Exchange.vy` | sample | vyper | 1 | ngon_ngu_evm | vyper 0.4.3 | ✅ |
| dev | `unchecked/Vuln_TokenVault.sol` | sample | solidity | 1 | ngon_ngu_evm, lap_ghep | solidity 0.8.28 | ✅ |
| heldout | `freerider/FreeRiderNFT.sol` | support | solidity | 0 | ngon_ngu_evm, trang_thai, kinh_te | solidity 0.8.28 | – |
| heldout | `freerider/Vuln_Marketplace.sol` | sample | solidity | 1 | ngon_ngu_evm, trang_thai, kinh_te | solidity 0.8.28 | ✅ |
| heldout | `puppet/Vuln_PuppetPool.vy` | sample | vyper | 1 | nguon_gia, kinh_te | vyper 0.4.3 | ✅ |
| heldout | `selfie/SelfiePool.vy` | support | vyper | 0 | quan_tri, kinh_te, lap_ghep | vyper 0.4.3 | – |
| heldout | `selfie/Vuln_SimpleGovernance.vy` | sample | vyper | 1 | quan_tri, kinh_te, lap_ghep | vyper 0.4.3 | ✅ |
| heldout | `sideentrance/Vuln_SideEntrancePool.sol` | sample | solidity | 1 | lap_ghep, trang_thai | solidity 0.8.28 | ✅ |
| heldout | `truster/Vuln_TrusterPool.sol` | sample | solidity | 1 | ngon_ngu_evm, lap_ghep | solidity 0.8.28 | ✅ |
| heldout | `unstoppable/Vuln_UnstoppableVault.vy` | sample | vyper | 1 | trang_thai, so_hoc | vyper 0.4.3 | ✅ |
