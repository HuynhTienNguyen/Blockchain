"""Evaluator-only normal-operation and negative-control checks for local RQ3 v2 samples."""

from __future__ import annotations

import boa
import pytest

from rq3.cohort.clean_setups import (
    BUNDLE,
    E18,
    ForkStateUnavailable,
    _distribution,
    build_clean_setup,
)


@pytest.mark.parametrize("sample_id", ["dvdf/the-rewarder", "dvdf/shards", "dvdf/climber"])
def test_clean_setup_rebuilds_independently(sample_id):
    with boa.env.anchor():
        first = build_clean_setup(sample_id)
        expected = (first.actors, first.initial, str(first.target.address))
    with boa.env.anchor():
        second = build_clean_setup(sample_id)
        assert (second.actors, second.initial, str(second.target.address)) == expected


def test_rewarder_valid_claim_and_negative_controls():
    with boa.env.anchor():
        setup = build_clean_setup("dvdf/the-rewarder")
        distributor = setup.contracts["distributor"]
        dvt = setup.contracts["dvt"]
        weth = setup.contracts["weth"]
        alice = setup.actors["alice"]
        assert distributor.owner() == setup.actors["deployer"]
        assert distributor.getNextBatchNumber(dvt.address) == 1
        assert distributor.getNextBatchNumber(weth.address) == 1
        assert setup.initial["alice_dvt"] == 2502024387994809
        assert setup.initial["alice_weth"] == 228382988128225

        before = (dvt.balanceOf(alice), weth.balanceOf(alice),
                  distributor.getRemaining(dvt.address), distributor.getRemaining(weth.address))
        with boa.env.prank(alice), boa.reverts():
            distributor.claimRewards(setup._evaluator_evidence["alice_claims"],
                                     setup._evaluator_evidence["tokens"])
        assert (dvt.balanceOf(alice), weth.balanceOf(alice),
                distributor.getRemaining(dvt.address), distributor.getRemaining(weth.address)) == before

        invalid = [(0, 1, 0, [])]
        with boa.env.prank(setup.actors["player"]), boa.reverts():
            distributor.claimRewards(invalid, [dvt.address])
        assert distributor.getRemaining(dvt.address) == before[2]
        assert dvt.balanceOf(setup.actors["player"]) == 0

        path = BUNDLE / "heldout" / "the_rewarder" / "dvt-distribution.json"
        _, proof, beneficiary = _distribution(path, 3)
        with boa.env.prank(beneficiary["address"]):
            distributor.claimRewards([(0, beneficiary["amount"], 0, proof)], [dvt.address])
        assert dvt.balanceOf(beneficiary["address"]) == beneficiary["amount"]
        assert distributor.getRemaining(dvt.address) == before[2] - beneficiary["amount"]


def test_shards_ordinary_fill_and_negative_controls():
    with boa.env.anchor():
        setup = build_clean_setup("dvdf/shards")
        market = setup.contracts["market"]
        dvt = setup.contracts["dvt"]
        nft = setup.contracts["nft"]
        staking = setup.contracts["staking"]
        buyer = setup.actors["player"]
        seller = setup.actors["seller"]
        assert setup.initial["offer_count"] == 1
        assert nft.ownerOf(0) == market.address
        assert market.feesInBalance() == setup.initial["market_dvt"] > 0
        assert dvt.balanceOf(staking.address) == 100_000 * E18
        assert dvt.balanceOf(buyer) == 0

        dvt.transfer(buyer, E18)
        with boa.env.prank(buyer):
            dvt.approve(market.address, E18)
            market.fill(1, E18)
        assert dvt.balanceOf(buyer) < E18
        after_fill = (dvt.balanceOf(market.address), dvt.balanceOf(buyer), market.getOffer(1))

        with boa.env.prank(seller), boa.reverts():
            market.cancel(1, 0)
        assert (dvt.balanceOf(market.address), dvt.balanceOf(buyer), market.getOffer(1)) == after_fill

        boa.env.time_travel(seconds=86_401)
        with boa.env.prank(buyer), boa.reverts():
            market.cancel(1, 0)
        assert (dvt.balanceOf(market.address), dvt.balanceOf(buyer), market.getOffer(1)) == after_fill
        assert dvt.balanceOf(staking.address) == setup.initial["staking_dvt"]


def test_climber_roles_scheduling_and_negative_controls():
    with boa.env.anchor():
        setup = build_clean_setup("dvdf/climber")
        timelock = setup.contracts["timelock"]
        vault = setup.contracts["vault"]
        dvt = setup.contracts["dvt"]
        player, proposer = setup.actors["player"], setup.actors["proposer"]
        role = bytes.fromhex("b09aa5aeb3702cfd50b6b62bc4532604938f21248a27a1d5ca736082b6819cc1")
        assert timelock.hasRole(role, proposer)
        assert not timelock.hasRole(role, player)
        assert vault.owner() == timelock.address
        assert setup.initial == {"vault_dvt": 10_000_000 * E18,
                                 "delay": 3600, "player_eth": 10**17}
        assert vault.getSweeper() == setup.actors["sweeper"]

        targets, values = [dvt.address], [0]
        data = [dvt.balanceOf.prepare_calldata(vault.address)]
        salt = bytes(32)
        with boa.env.prank(player), boa.reverts():
            timelock.schedule(targets, values, data, salt)
        with boa.env.prank(player), boa.reverts():
            timelock.updateDelay(3601)
        with boa.env.prank(player), boa.reverts():
            timelock.execute(targets, values, data, salt)
        assert dvt.balanceOf(vault.address) == setup.initial["vault_dvt"]
        assert timelock.delay() == setup.initial["delay"]

        with boa.env.prank(proposer):
            timelock.schedule(targets, values, data, salt)
        operation_id = timelock.getOperationId(targets, values, data, salt)
        assert timelock.getOperationState(operation_id) == 1  # Scheduled
        assert dvt.balanceOf(vault.address) == setup.initial["vault_dvt"]


@pytest.mark.parametrize("sample_id,block", [
    ("dvdf/curvy-puppet", 20190356),
    ("dvdf/puppet-v3", 15450164),
])
def test_fork_samples_explicitly_blocked_without_snapshot(sample_id, block):
    with pytest.raises(ForkStateUnavailable, match=str(block)):
        build_clean_setup(sample_id)
