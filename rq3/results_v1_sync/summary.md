# RQ3 Summary

## Mode Summary (/6 samples)

| Mode | Flagged | Candidate | Oracle replayed | Ground-truth validated | Manually validated | Runs (F/Ex/To/Err) | Replays |
|---|---:|---:|---:|---:|---:|---|---|
| S | 4/6 | 0/6 | 0/6 | 0/6 | 0/6 | 4/2/0/0 | 0/0 |
| D | 4/6 | 4/6 | 4/6 | 1/6 | 0/6 | 14/14/2/0 | 5/14 |
| G | 4/6 | 4/6 | 4/6 | 1/6 | 0/6 | 16/14/0/0 | 5/16 |

## Per-Sample Breakdown

| Sample | Mode | Flagged | Cand | Oracle replayed | Ground-truth validated | Manually validated | Found/Ex/To/Err | Median s | Oracle gap |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| freerider/Vuln_Marketplace.sol | S | 0 | 0 | 0 | 0 | 0 | 0/1/0/0 | - | 0 |
| freerider/Vuln_Marketplace.sol | D | 0 | 1 | 1 | 0 | 0 | 5/0/0/0 | 0.627 | 0 |
| freerider/Vuln_Marketplace.sol | G | 0 | 1 | 1 | 0 | 0 | 5/0/0/0 | 0.552 | 0 |
| puppet/Vuln_PuppetPool.vy | S | 1 | 0 | 0 | 0 | 0 | 1/0/0/0 | 0.163 | 0 |
| puppet/Vuln_PuppetPool.vy | D | 1 | 1 | 1 | 0 | 0 | 1/4/0/0 | 37.772 | 0 |
| puppet/Vuln_PuppetPool.vy | G | 1 | 1 | 1 | 0 | 0 | 1/4/0/0 | 22.059 | 0 |
| selfie/Vuln_SimpleGovernance.vy | S | 0 | 0 | 0 | 0 | 0 | 0/1/0/0 | - | 0 |
| selfie/Vuln_SimpleGovernance.vy | D | 0 | 0 | 0 | 0 | 0 | 0/5/0/0 | - | 0 |
| selfie/Vuln_SimpleGovernance.vy | G | 0 | 0 | 0 | 0 | 0 | 0/5/0/0 | - | 0 |
| sideentrance/Vuln_SideEntrancePool.sol | S | 1 | 0 | 0 | 0 | 0 | 1/0/0/0 | 0.027 | 0 |
| sideentrance/Vuln_SideEntrancePool.sol | D | 1 | 1 | 1 | 0 | 0 | 3/0/2/0 | 185.480 | 0 |
| sideentrance/Vuln_SideEntrancePool.sol | G | 1 | 1 | 1 | 0 | 0 | 5/0/0/0 | 5.064 | 0 |
| truster/Vuln_TrusterPool.sol | S | 1 | 0 | 0 | 0 | 0 | 1/0/0/0 | 0.034 | 0 |
| truster/Vuln_TrusterPool.sol | D | 1 | 0 | 0 | 0 | 0 | 0/5/0/0 | - | 0 |
| truster/Vuln_TrusterPool.sol | G | 1 | 0 | 0 | 0 | 0 | 0/5/0/0 | - | 0 |
| unstoppable/Vuln_UnstoppableVault.vy | S | 1 | 0 | 0 | 0 | 0 | 1/0/0/0 | 0.215 | 0 |
| unstoppable/Vuln_UnstoppableVault.vy | D | 1 | 1 | 1 | 1 | 0 | 5/0/0/0 | 5.114 | 0 |
| unstoppable/Vuln_UnstoppableVault.vy | G | 1 | 1 | 1 | 1 | 0 | 5/0/0/0 | 1.029 | 0 |
