import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28440
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28441
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28442
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28443
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28444
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28445
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28446
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28447
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28448
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28449
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28450
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28451
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28452
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28453
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28454
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28455
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28456
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28457
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28458
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28459
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28460
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28461
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28462
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28463
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28464

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53998500 <= b) (hhi : b < 53999000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53998520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28440 b hb (by omega) hk0
  by_cases hk1 : b < 53998540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28441 b hb (by omega) hk1
  by_cases hk2 : b < 53998560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28442 b hb (by omega) hk2
  by_cases hk3 : b < 53998580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28443 b hb (by omega) hk3
  by_cases hk4 : b < 53998600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28444 b hb (by omega) hk4
  by_cases hk5 : b < 53998620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28445 b hb (by omega) hk5
  by_cases hk6 : b < 53998640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28446 b hb (by omega) hk6
  by_cases hk7 : b < 53998660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28447 b hb (by omega) hk7
  by_cases hk8 : b < 53998680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28448 b hb (by omega) hk8
  by_cases hk9 : b < 53998700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28449 b hb (by omega) hk9
  by_cases hk10 : b < 53998720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28450 b hb (by omega) hk10
  by_cases hk11 : b < 53998740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28451 b hb (by omega) hk11
  by_cases hk12 : b < 53998760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28452 b hb (by omega) hk12
  by_cases hk13 : b < 53998780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28453 b hb (by omega) hk13
  by_cases hk14 : b < 53998800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28454 b hb (by omega) hk14
  by_cases hk15 : b < 53998820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28455 b hb (by omega) hk15
  by_cases hk16 : b < 53998840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28456 b hb (by omega) hk16
  by_cases hk17 : b < 53998860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28457 b hb (by omega) hk17
  by_cases hk18 : b < 53998880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28458 b hb (by omega) hk18
  by_cases hk19 : b < 53998900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28459 b hb (by omega) hk19
  by_cases hk20 : b < 53998920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28460 b hb (by omega) hk20
  by_cases hk21 : b < 53998940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28461 b hb (by omega) hk21
  by_cases hk22 : b < 53998960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28462 b hb (by omega) hk22
  by_cases hk23 : b < 53998980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28463 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28464 b hb (by omega) (by omega)
