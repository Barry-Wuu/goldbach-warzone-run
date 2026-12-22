import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20500
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20501
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20502
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20503
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20504
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20505
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20506
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20507
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20508
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20509
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20510
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20511
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20512
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20513
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20514
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20515
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20516
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20517
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20518
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20519
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20520
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20521
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20522
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20523
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20524

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 54970000 <= b) (hhi : b < 54970500) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 54970020
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20500 b hb (by omega) hk0
  by_cases hk1 : b < 54970040
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20501 b hb (by omega) hk1
  by_cases hk2 : b < 54970060
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20502 b hb (by omega) hk2
  by_cases hk3 : b < 54970080
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20503 b hb (by omega) hk3
  by_cases hk4 : b < 54970100
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20504 b hb (by omega) hk4
  by_cases hk5 : b < 54970120
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20505 b hb (by omega) hk5
  by_cases hk6 : b < 54970140
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20506 b hb (by omega) hk6
  by_cases hk7 : b < 54970160
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20507 b hb (by omega) hk7
  by_cases hk8 : b < 54970180
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20508 b hb (by omega) hk8
  by_cases hk9 : b < 54970200
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20509 b hb (by omega) hk9
  by_cases hk10 : b < 54970220
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20510 b hb (by omega) hk10
  by_cases hk11 : b < 54970240
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20511 b hb (by omega) hk11
  by_cases hk12 : b < 54970260
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20512 b hb (by omega) hk12
  by_cases hk13 : b < 54970280
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20513 b hb (by omega) hk13
  by_cases hk14 : b < 54970300
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20514 b hb (by omega) hk14
  by_cases hk15 : b < 54970320
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20515 b hb (by omega) hk15
  by_cases hk16 : b < 54970340
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20516 b hb (by omega) hk16
  by_cases hk17 : b < 54970360
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20517 b hb (by omega) hk17
  by_cases hk18 : b < 54970380
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20518 b hb (by omega) hk18
  by_cases hk19 : b < 54970400
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20519 b hb (by omega) hk19
  by_cases hk20 : b < 54970420
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20520 b hb (by omega) hk20
  by_cases hk21 : b < 54970440
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20521 b hb (by omega) hk21
  by_cases hk22 : b < 54970460
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20522 b hb (by omega) hk22
  by_cases hk23 : b < 54970480
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20523 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20524 b hb (by omega) (by omega)
