// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

/**
 * @title ProofOfLocation
 * @dev The core Smart Contract anchored on the GoQuorum blockchain.
 *      Accepts asymmetric cryptographic location proofs (DistanceClaims)
 *      from Witnesses confirming the proximity of the Prover.
 */
contract ProofOfLocation {
    struct DistanceClaim {
        address witness;       // The authenticated witness node logging the distance
        address prover;        // The prover being ranged
        uint256 t_roundB;      // Hardware Time of Flight (Round Trip) from the Prover's clock
        uint256 t_replyB;      // Hardware processing delay (Reply Time) from the Prover's clock
        uint256 dist_cm_x100;  // Pre-calculated distance in cm × 100 for fixed-point precision
        uint256 timestamp;     // Block timestamp finalizing the location proof
    }

    DistanceClaim[] public claims; // Append-only ledger mapping all finalized physical claims

    // Event emitted allowing lightweight dApps and backends (e.g. verifier_script.py)
    // to listen asynchronously without full node synchronization overhead.
    event DistanceClaimRecorded(
        address indexed witness,
        address indexed prover,
        uint256 t_roundB,
        uint256 t_replyB,
        uint256 dist_cm_x100,
        uint256 timestamp
    );

    /**
     * @dev Commits a new UWB ranging claim to the blockchain.
     *      Restricted implicitly to only addresses broadcasting via the local bat0 mesh nodes
     */
    function recordDistanceClaim(
        address prover,
        uint256 t_roundB,
        uint256 t_replyB,
        uint256 dist_cm_x100
    ) external {
        claims.push(DistanceClaim({
            witness: msg.sender,  // Enforces source identity via the invoking key (nodekey)
            prover: prover,
            t_roundB: t_roundB,
            t_replyB: t_replyB,
            dist_cm_x100: dist_cm_x100, // Distance scaled by 100 to avoid floating point in EVM
            timestamp: block.timestamp  // True deterministic timestamp achieved via IBFT consensus
        }));

        emit DistanceClaimRecorded(
            msg.sender,
            prover,
            t_roundB,
            t_replyB,
            dist_cm_x100,
            block.timestamp
        );
    }

    function getClaimCount() external view returns (uint256) {
        return claims.length;
    }
}
